"""Exercise model failover through the validation CLI with a synthetic provider."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).parents[1]
REPORT = "# PR Validation Report\n## Validation Outcome\n- **Status**: PASS ✅\n- **Critical Issues**: 0\n"
PRIVATE = "PRIVATE_MODEL_ERROR_SENTINEL"


class ModelAvailabilityTests(unittest.TestCase):
    def run_validation(self, error, *, fallback=True, fallback_error=None, verdict="PASS", legacy_cleanup=False, max_retries=0, grounding_error=None):
        with tempfile.TemporaryDirectory() as directory:
            temp = Path(directory)
            for args in (
                ["init", "-b", "main"],
                ["-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "--allow-empty", "-m", "test: fixture"],
                ["branch", "feature"],
            ):
                subprocess.run(["git", *args], cwd=temp, check=True, capture_output=True)
            prompt = temp / "prompt.md"
            prompt.write_text("Review the current diff.")
            calls = temp / "calls"
            output = temp / "outputs"
            report = temp / "report.md"
            provider_temp = temp / "provider-temp"
            provider_temp.mkdir()
            fake = temp / "opencode"
            fake.write_text('''#!/usr/bin/env python3
import json, os, sys
with open(os.environ["TEST_PROMPT_CAPTURE"], "w") as stream:
    stream.write(sys.stdin.read())
model = sys.argv[sys.argv.index("-m") + 1]
if os.environ.get("TEST_LEGACY_CLEANUP") == "true":
    from pathlib import Path
    for name in ("validation-full-output.md", "validation-provider-stderr.log"):
        Path("/tmp", name).unlink(missing_ok=True)
with open(os.environ["TEST_CALLS"], "a") as stream:
    stream.write(model + "\\n")
error = json.loads(os.environ["TEST_PRIMARY_ERROR"] if model.endswith("primary") else os.environ["TEST_FALLBACK_ERROR"])
if error:
    print(json.dumps({"type": "error", "error": error}))
    sys.exit(1)
if os.environ.get("TEST_GROUNDING_ERROR"):
    from pathlib import Path
    Path(os.environ["USABLE_GROUNDING_LEDGER"]).write_text(json.dumps({
        "fragment_id": "11111111-1111-4111-8111-111111111111",
        "status": "failed", "error": os.environ["TEST_GROUNDING_ERROR"],
        "denial_reason": "PRIVATE_DIAGNOSTIC_CANARY",
    }) + "\\n")
report = os.environ["TEST_REPORT"]
for event in [
    {"type":"step_start", "part":{"type":"step-start", "messageID":"answer"}},
    {"type":"text", "part":{"type":"text", "messageID":"answer", "text":report, "time":{"end":1}}},
    {"type":"step_finish", "part":{"type":"step-finish", "messageID":"answer", "reason":"stop"}},
]:
    print(json.dumps(event))
''')
            fake.chmod(0o755)
            env = os.environ.copy()
            env.pop("VALIDATE_SH_LIBRARY_ONLY", None)
            env.pop("VALIDATION_DEADLINE_EPOCH", None)
            env.update({
                "PATH": str(temp) + os.pathsep + env["PATH"],
                "RUNNER_TEMP": str(provider_temp),
                "ACTION_PATH": str(ROOT), "PROVIDER": "opencode",
                "OPENCODE_PROVIDER": "openrouter", "OPENCODE_MODEL": "openai/primary",
                "FALLBACK_OPENCODE_PROVIDER": "openrouter" if fallback else "",
                "FALLBACK_OPENCODE_MODEL": "anthropic/fallback" if fallback else "",
                "BASE_BRANCH": "main", "HEAD_BRANCH": "feature",
                "PR_NUMBER": "1", "PR_TITLE": "test", "PR_URL": "https://example.invalid/pr/1",
                "PR_AUTHOR": "test", "PR_DESCRIPTION": "test",
                "PROMPT_FILE": str(prompt), "PROMPT_OUTPUT_DIR": str(temp),
                "USABLE_GROUNDING_LEDGER": str(temp / "ledger"),
                "USABLE_REQUIRED_FRAGMENTS_FILE": str(temp / "required"),
                "USABLE_REQUIRED_GROUNDING_FILE": str(temp / "grounding"),
                "GROUNDING_PREFETCH_FAILED": "false", "REPORT_VISIBILITY": "metadata-only",
                "VALIDATION_REPORT_PATH": str(report), "GITHUB_OUTPUT": str(output),
                "MAX_RETRIES": str(max_retries), "VALIDATION_TIMEOUT_MINUTES": "1",
                "TEST_CALLS": str(calls), "TEST_PRIMARY_ERROR": json.dumps(error),
                "TEST_PROMPT_CAPTURE": str(temp / "captured-prompt"),
                "TEST_FALLBACK_ERROR": json.dumps(fallback_error),
                "TEST_REPORT": REPORT.replace("PASS", verdict),
                "TEST_LEGACY_CLEANUP": "true" if legacy_cleanup else "false",
            })
            env["TEST_GROUNDING_ERROR"] = grounding_error or ""
            completed = subprocess.run(
                ["bash", str(ROOT / "scripts/validate.sh")], cwd=temp, env=env,
                capture_output=True, text=True, timeout=15,
            )
            self.assertNotIn(PRIVATE, completed.stdout + completed.stderr)
            self.assertEqual(list(provider_temp.iterdir()), [], "private transcripts were not cleaned")
            if calls.exists():
                sent = (temp / "captured-prompt").read_text()
                self.assertIn("Final Verdict Contract (Action-Owned)", sent)
                self.assertTrue(sent.rstrip().endswith("Return the report in your final assistant answer."))
            return completed, calls.read_text().splitlines() if calls.exists() else [], output.read_text() if output.exists() else ""

    def test_cli_incomplete_grounding_logs_only_safe_diagnostics_and_stays_failed(self):
        for error, safe_code in (("http_403", "http_403"),
                                 ("invalid_invocation", "invalid_invocation"),
                                 ("PRIVATE_DIAGNOSTIC_CANARY", "unknown")):
            with self.subTest(error=error):
                result, calls, outputs = self.run_validation(None, grounding_error=error)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(calls, ["openrouter/openai/primary"])
                self.assertIn('"error_codes":["' + safe_code + '"]', result.stdout)
                self.assertIn('"failed_count":1', result.stdout)
                self.assertIn("grounding_status=incomplete", outputs)
                self.assertIn("validation_status=error", outputs)
                self.assertNotIn("11111111-1111-4111-8111-111111111111", result.stdout + result.stderr)
                self.assertNotIn("PRIVATE_DIAGNOSTIC_CANARY", result.stdout + result.stderr)

    def test_nested_legacy_cleanup_cannot_erase_live_transcript(self):
        result, calls, outputs = self.run_validation(None, legacy_cleanup=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(calls, ["openrouter/openai/primary"])
        self.assertIn("validation_status=passed", outputs)

    def test_explicit_missing_model_uses_same_provider_fallback(self):
        for error in (
            {"name": "ProviderModelNotFoundError", "data": {"message": PRIVATE}},
            {"name": "APIError", "data": {"code": "model_not_found", "statusCode": 404, "isRetryable": False, "message": PRIVATE}},
        ):
            with self.subTest(error=error):
                result, calls, outputs = self.run_validation(error)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertEqual(calls, ["openrouter/openai/primary", "openrouter/anthropic/fallback"])
                self.assertIn("validation_status=passed", outputs)

    def test_auth_billing_and_opaque_errors_never_fall_back(self):
        for error in (
            {"name": "APIError", "data": {"statusCode": 401, "isRetryable": False, "message": PRIVATE}},
            {"name": "APIError", "data": {"statusCode": 402, "isRetryable": False, "message": PRIVATE}},
            {"name": "UnknownError", "data": {"message": PRIVATE}},
            {"name": "ContextOverflowError", "data": {"isRetryable": False, "message": PRIVATE}},
            {"name": "ContextOverflowError", "data": {"message": PRIVATE}},
            {"name": "ProviderModelNotFoundError", "data": {"statusCode": 403, "isRetryable": False, "message": PRIVATE}},
            {"name": "ProviderModelNotFoundError", "data": {"code": "invalid_api_key", "isRetryable": False, "message": PRIVATE}},
        ):
            with self.subTest(error=error):
                result, calls, outputs = self.run_validation(error)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertEqual(calls, ["openrouter/openai/primary"])
                self.assertIn("validation_status=error", outputs)

    def test_missing_model_without_fallback_fails(self):
        result, calls, outputs = self.run_validation({"name": "ProviderModelNotFoundError"}, fallback=False)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(calls, ["openrouter/openai/primary"])
        self.assertIn("validation_status=error", outputs)

    def test_context_without_configured_fallback_preserves_retry_limit(self):
        result, calls, outputs = self.run_validation(
            {"name": "ContextOverflowError", "data": {"isRetryable": True, "message": PRIVATE}},
            fallback=False, max_retries=1,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(calls, ["openrouter/openai/primary"] * 2)
        self.assertIn("validation_status=error", outputs)

    def test_context_on_fallback_preserves_its_retry_limit(self):
        result, calls, outputs = self.run_validation(
            {"name": "ProviderModelNotFoundError"},
            fallback_error={"name": "ContextOverflowError", "data": {"isRetryable": True, "message": PRIVATE}},
            max_retries=1,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(calls, ["openrouter/openai/primary"] + ["openrouter/anthropic/fallback"] * 2)
        self.assertIn("validation_status=error", outputs)

    def test_both_models_missing_fails_after_one_fallback(self):
        error = {"name": "ProviderModelNotFoundError", "data": {"message": PRIVATE}}
        result, calls, outputs = self.run_validation(error, fallback_error=error)
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("validation_status=error", outputs)

    def test_fallback_failed_verdict_is_preserved_for_action_gate(self):
        result, calls, outputs = self.run_validation({"name": "ProviderModelNotFoundError"}, verdict="FAIL")
        # The composite action applies fail-on-critical to these outputs.
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 2)
        self.assertIn("validation_status=failed", outputs)
        self.assertIn("validation_passed=false", outputs)


if __name__ == "__main__":
    unittest.main()
