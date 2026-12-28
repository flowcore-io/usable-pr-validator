"""Publication proof never overrides the action's default failure policy."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
ACTION = (ROOT / "action.yml").read_text()
BLOCK = ACTION.split("    - name: Qualify published infrastructure error for optional caller policy\n", 1)[1].split("    - name: Fail on Critical Violations", 1)[0]
SCRIPT = "\n".join(line[8:] for line in BLOCK.split("      run: |\n", 1)[1].splitlines())
GOOD = dict(VALIDATION_STATUS="error", VALIDATION_OUTCOME="failure", GROUNDING_STATUS="complete",
    REPORT_READY="true", ARTIFACT_OUTCOME="success", ARTIFACT_URL="https://github.com/example/artifact",
    COMMENT_MODE="update", COMMENT_OUTCOME="success", CLEANUP_OUTCOME="success",
    ENCRYPTED_RECIPIENT="", ENCRYPTED_OUTCOME="skipped")

class PublishedErrorEligibilityTests(unittest.TestCase):
    def eligible(self, **changes):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            result = subprocess.run(["bash", "-c", SCRIPT], env={**os.environ, **GOOD, **changes,
                "GITHUB_OUTPUT": str(output)}, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout + result.stderr, "")
            return output.read_text() == "eligible=true\n"

    def test_only_published_complete_error_qualifies(self):
        self.assertTrue(self.eligible())
        self.assertTrue(self.eligible(VALIDATION_OUTCOME="success", COMMENT_MODE="new"))
        self.assertTrue(self.eligible(ENCRYPTED_RECIPIENT="synthetic", ENCRYPTED_OUTCOME="success"))

    def test_all_failure_and_missing_signals_fail_closed(self):
        for key in GOOD:
            with self.subTest(key=key):
                if key in ("ENCRYPTED_RECIPIENT", "ENCRYPTED_OUTCOME"):
                    continue
                self.assertFalse(self.eligible(**{key: ""}))
        for key in ("ARTIFACT_OUTCOME", "COMMENT_OUTCOME", "CLEANUP_OUTCOME"):
            for value in ("failure", "skipped", "cancelled", "unknown"):
                self.assertFalse(self.eligible(**{key: value}))
        for value in ("failed", "passed", "unknown"):
            self.assertFalse(self.eligible(VALIDATION_STATUS=value))
        for count in ("0", "1", "5"):
            self.assertFalse(self.eligible(VALIDATION_STATUS="failed", CRITICAL_ISSUES=count))
        self.assertFalse(self.eligible(GROUNDING_STATUS="incomplete"))
        self.assertFalse(self.eligible(COMMENT_MODE="none"))
        self.assertFalse(self.eligible(VALIDATION_OUTCOME="skipped"))
        self.assertFalse(self.eligible(ENCRYPTED_RECIPIENT="synthetic", ENCRYPTED_OUTCOME="failure"))

    def test_default_action_failure_and_real_step_bindings_preserved(self):
        self.assertIn("if: always()", BLOCK)
        self.assertIn("steps.report-artifact.outcome", BLOCK)
        self.assertIn("steps.report-comment.outcome", BLOCK)
        self.assertIn("steps.cleanup.outcome", BLOCK)
        self.assertIn("steps.encrypted-report-artifact.outcome", BLOCK)
        self.assertLess(ACTION.index("    - name: Cleanup Secrets"), ACTION.index("    - name: Qualify published"))
        self.assertIn("steps.validate.outputs.validation_passed == 'false'", ACTION.split("    - name: Fail on Critical Violations", 1)[1])
        self.assertIn("exit 1", ACTION.split("    - name: Fail on Critical Violations", 1)[1])
        self.assertNotIn("continue-on-error:", ACTION)
