"""Privacy and fail-closed checks through the public report-parser CLI."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
PRIVATE = "PRIVATE_REJECTED_REPORT_CUSTOMER_TOKEN"


class VerdictShapeCliTests(unittest.TestCase):
    def parse(self, fields, *, prefix="", outcome="## Validation Outcome", tail=""):
        with tempfile.TemporaryDirectory() as directory:
            report = Path(directory) / "report.md"
            report.write_text(prefix + "# PR Validation Report\n## Summary\n" + PRIVATE + "\n" + outcome + "\n" + fields + tail)
            result = subprocess.run(
                ["python3", str(ROOT / "scripts/parse-validation-report.py"), str(report)],
                capture_output=True, text=True, timeout=5,
            )
        self.assertNotIn(PRIVATE, result.stdout + result.stderr)
        lines = [line for line in result.stderr.splitlines() if line.startswith("Verdict shape diagnostics: ")]
        metadata = json.loads(lines[0].split(": ", 1)[1]) if lines else None
        return result, metadata

    def test_colon_inside_bold_is_diagnosed_without_accepting_it(self):
        result, metadata = self.parse("- **Status:** PASS\n- **Critical Issues:** 0")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(metadata["canonical_status_count"], 0)
        self.assertEqual(metadata["status_label_count"], 1)
        self.assertEqual(metadata["critical_label_count"], 1)
        self.assertIn("colon_inside_bold", metadata["format_hints"])

    def test_missing_and_duplicate_fields_have_distinct_counts(self):
        for fields, statuses, counts in (
            ("- **Status**: PASS", 1, 0),
            ("- **Status**: PASS\n- **Status**: FAIL\n- **Critical Issues**: 0", 2, 1),
            ("- **Status**: PASS\n- **Critical Issues**: 0\n- **Critical Issues**: 1", 1, 2),
        ):
            with self.subTest(fields=fields):
                result, metadata = self.parse(fields)
                self.assertEqual(result.returncode, 1)
                self.assertEqual(metadata["canonical_status_count"], statuses)
                self.assertEqual(metadata["canonical_critical_count"], counts)

    def test_noncanonical_formats_get_only_fixed_hints(self):
        for fields, hint in (
            ("* **Status**: PASS\n* **Critical Issues**: 0", "alternate_bullet"),
            ("  - **Status**: PASS\n  - **Critical Issues**: 0", "indented_fields"),
            ("| **Status** | PASS |\n| **Critical Issues** | 0 |", "table_fields"),
            ("- **Status**: [PASS ✅ | FAIL ❌]\n- **Critical Issues**: [count]", "placeholder_fields"),
        ):
            with self.subTest(hint=hint):
                result, metadata = self.parse(fields)
                self.assertEqual(result.returncode, 1)
                self.assertIn(hint, metadata["format_hints"])

    def test_multiple_outcomes_remain_rejected(self):
        result, metadata = self.parse("- **Status**: PASS\n- **Critical Issues**: 0", tail="\n## Validation Outcome\n- **Status**: FAIL\n- **Critical Issues**: 1")
        self.assertEqual(result.returncode, 1)
        self.assertEqual(metadata["outcome_count"], 2)

    def test_diagnostic_scan_is_bounded(self):
        result, metadata = self.parse("bad field", tail="Status " * (300 * 1024))
        self.assertEqual(result.returncode, 1)
        self.assertTrue(metadata["input_truncated"])
        self.assertLess(len(result.stderr), 1000)

    def test_valid_failed_verdict_is_preserved_without_diagnostics(self):
        result, metadata = self.parse("- **Status**: FAIL\n- **Critical Issues**: 0")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout), {"status": "failed", "passed": False, "critical_issues": 0})
        self.assertIsNone(metadata)


if __name__ == "__main__":
    unittest.main()
