"""Synthetic two-attempt failure diagnostics through verifier and public CLI."""
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_structured_report import DRIVER, REPORT, fixture, evaluate

ROOT = Path(__file__).parents[1]
PRIVATE = "PRIVATE_REPORT_QUERY_TOKEN_PATH_UUID_CANARY"
WORKSPACE = "11111111-1111-4111-8111-111111111111"


class DiagnosticsTests(unittest.TestCase):
    def test_final_compound_rejection_publishes_only_fixed_shape(self):
        import copy
        cases = []
        missing_read = fixture()
        del missing_read[1]
        cases.append((missing_read, False, "one", True, True))
        no_call = fixture()
        no_call[-1]["parts"] = []
        cases.append((no_call, True, "zero", False, False))
        additional = fixture()
        extra = copy.deepcopy(additional[-1]["parts"][0])
        extra["id"] = "extra"
        additional[-1]["parts"].append(extra)
        cases.append((additional, True, "multiple", False, False))
        wrong_tool = fixture()
        wrong_tool[-1]["parts"][0]["tool"] = "read"
        cases.append((wrong_tool, True, "one", False, False))
        mismatch = fixture()
        mismatch[-1]["parts"][0]["state"]["input"] = {"report": PRIVATE}
        cases.append((mismatch, True, "one", True, False))
        for messages, read, count, tool, match in cases:
            value = self.publication(messages)
            self.assertEqual(value["error_codes"], ["structured_read_or_final_missing"])
            self.assertIs(value["retryable"], False)
            self.assertEqual(value["verification_diagnostics"], [{"final_evidence": {
                "approved_changed_read": read, "tool_count": count,
                "structured_output_only": tool, "exact_input_match": match}}])
        # Delayed final submission in a separate terminal assistant turn remains valid.
        self.assertEqual(evaluate(fixture())["status"], "failed")

    def test_final_evidence_publication_rejects_arbitrary_fields_and_types(self):
        valid = {"approved_changed_read": True, "tool_count": "one",
                 "structured_output_only": True, "exact_input_match": False}
        for key in [*valid, PRIVATE]:
            bad = dict(valid, **{key: PRIVATE})
            wire = json.dumps({"type": "error", "error": {"name": "StructuredOutputError", "data": {
                "code": "structured_read_or_final_missing", "isRetryable": False, "finalEvidence": bad}}})
            self.assertNotIn("verification_diagnostics", self.cli(wire))

    def test_finding_failure_is_nonretryable_and_never_publishes_manifest(self):
        messages = fixture(REPORT[:-1] + "1")
        messages[-1]["info"]["structured"]["criticalFindings"][0]["causalPath"] = PRIVATE
        messages[-1]["info"]["structured"]["criticalFindings"][0]["triggerLine"] = 2
        value = self.publication(messages)
        self.assertEqual(value["error_codes"], ["structured_finding_uninspected"])
        self.assertIs(value["retryable"], False)
        self.assertNotIn("verification_diagnostics", value)

    def test_completion_publication_is_fixed_bounded_and_consistent(self):
        valid={'reason':'inspection_pending','attempts_used':2,'recovery_used':True}
        def wire(value, code='structured_review_incomplete'):
            return json.dumps({'type':'error','error':{'name':'StructuredOutputError','data':{
                'code':code,'isRetryable':False,'completionFailure':value}}})
        result=self.cli(wire(valid))
        self.assertIs(result['retryable'],False)
        self.assertEqual(result['verification_diagnostics'],[{'completion_failure':valid}])
        for key,value in [('reason',PRIVATE),('reason',[PRIVATE]),('attempts_used',True),
                          ('attempts_used',0),('attempts_used',3),('recovery_used',False),
                          ('recovery_used',PRIVATE),(PRIVATE,PRIVATE)]:
            self.assertNotIn('verification_diagnostics',self.cli(wire(dict(valid,**{key:value}))))
        self.assertNotIn('verification_diagnostics',self.cli(wire(valid,'structured_completion_invalid')))

    def publication(self, messages):
        main = DRIVER["main"]
        def run(*_): return evaluate(messages)
        with tempfile.TemporaryDirectory() as tmp, patch.object(sys, "argv", ["test", "p", "m", tmp]), \
                patch.object(sys, "stdin", io.StringIO(PRIVATE)), \
                patch.object(sys, "stdout", io.StringIO()) as output, \
                patch.object(sys, "stderr", io.StringIO()) as errors, \
                patch.object(Path, "read_text", return_value="{}"), patch.dict(main.__globals__, run=run):
            self.assertEqual(main(), 1)
            self.assertEqual(errors.getvalue(), "")
            wire = output.getvalue()
        self.assertNotIn(PRIVATE, wire)
        return self.cli(wire)

    def cli(self, wire):
        with tempfile.TemporaryDirectory() as tmp:
            out, err = Path(tmp) / "out", Path(tmp) / "err"
            out.write_text(wire)
            err.write_text(PRIVATE)
            proc = subprocess.run([sys.executable, str(ROOT / "scripts/summarize-provider-error.py"),
                                   "--provider", "opencode", "--stdout-file", str(out),
                                   "--stderr-file", str(err)], capture_output=True, text=True, timeout=5)
        self.assertEqual(proc.returncode, 0)
        self.assertEqual(proc.stderr, "")
        self.assertNotIn(PRIVATE, proc.stdout)
        self.assertNotIn(WORKSPACE, proc.stdout)
        return json.loads(proc.stdout)

    def test_primary_duplicate_and_fallback_discovery_are_distinct_terminal_failures(self):
        report = REPORT.replace("## Validation Outcome", "## Grounding Status\n- **Status**: COMPLETE\n" + PRIVATE + "\n## Validation Outcome")
        primary = self.publication(fixture(report))
        self.assertEqual(primary["error_codes"], ["structured_verdict_status_duplicate"])
        self.assertIs(primary["retryable"], False)
        self.assertEqual(primary["verification_diagnostics"], [{"verdict_shape": {
            "outcome_sections": 1, "status_total": 2, "critical_total": 1, "status_outcome": 1,
            "status_grounding": 1, "status_other": 0, "truncated": False}}])
        messages = fixture()
        call = messages[1]["parts"][0]
        call["tool"] = "grounding_fragment"
        call["state"].update(status="error", input={"uuid": WORKSPACE}, error="MCP error -32602 Invalid grounding request " + PRIVATE)
        with patch.dict(os.environ, WORKSPACE_ID=WORKSPACE):
            fallback = self.publication(messages)
        self.assertEqual(fallback["error_codes"], ["structured_discovery_error"])
        self.assertIs(fallback["retryable"], False)
        self.assertEqual(fallback["verification_diagnostics"], [{"tool_failure": {
            "tool": "grounding", "category": "invalid_request", "argument_shape": "workspace_id",
            "error_truncated": False}}])
        self.assertNotIn("verdict_shape", json.dumps(fallback))
        # Instrumentation does not turn valid FAIL/0 into a parse failure or PASS.
        self.assertEqual(evaluate(fixture()), {"status": "failed", "passed": False, "critical_issues": 0})

    def test_same_outcome_duplicates_and_other_sections_remain_rejected(self):
        for insert, category in (("- **Status**: PASS\n", "status_outcome"),
                                 ("## Summary\n- **Status**: COMPLETE\n", "status_other")):
            report = REPORT + "\n" + insert + PRIVATE
            value = self.publication(fixture(report))
            self.assertEqual(value["error_codes"], ["structured_verdict_status_duplicate"])
            self.assertGreaterEqual(value["verification_diagnostics"][0]["verdict_shape"][category], 1)

    def test_tool_categories_are_bounded_not_output_or_argument_content(self):
        for tool, error, category in (("usable_agentic-search-fragments", "fetch failed", "transport"),
                                      ("grounding_fragment", "not found", "not_found"),
                                      ("grounding_fragment", "opaque", "other")):
            messages = fixture()
            call = messages[1]["parts"][0]
            call["tool"] = tool
            call["state"].update(status="error", error=error + " " + PRIVATE,
                                  output=PRIVATE, input={PRIVATE: PRIVATE})
            value = self.publication(messages)
            self.assertEqual(value["verification_diagnostics"][0]["tool_failure"]["category"], category)
        shape = DRIVER["verdict_diagnostics"](("- **Status**: " + PRIVATE + "\n") * 1200)
        self.assertEqual(shape["verdictShape"]["status_total"], 1000)
        self.assertNotIn(PRIVATE, json.dumps(shape))
        self.assertTrue(DRIVER["verdict_diagnostics"]("x" * (1024 * 1024 + 1))["verdictShape"]["truncated"])

    def test_expected_protocol_accesses_have_fixed_stage_and_field_categories(self):
        cases = [
            ((0, "info"), "user_header", "message_header"),
            ((0, "info", "role"), "user_header", "role"),
            ((0, "info", "id"), "message_ids", "message_identity"),
            ((1, "parts"), "assistant_header", "parts"),
            ((1, "info", "sessionID"), "assistant_header", "session_identity"),
            ((1, "info", "parentID"), "assistant_header", "parent_identity"),
            ((1, "info", "providerID"), "assistant_header", "provider_identity"),
            ((1, "info", "modelID"), "assistant_header", "model_identity"),
            ((1, "info", "time"), "assistant_header", "timing"),
            ((1, "info", "time", "completed"), "assistant_header", "completion"),
            ((1, "info", "finish"), "assistant_header", "finish"),
            ((1, "parts", 0, "messageID"), "part_header", "part_message_identity"),
            ((1, "parts", 0, "sessionID"), "part_header", "session_identity"),
            ((1, "parts", 0, "type"), "part_header", "part_type"),
            ((1, "parts", 0, "state"), "tool_state", "tool_state"),
            ((1, "parts", 0, "state", "status"), "tool_state", "tool_status"),
            ((1, "parts", 0, "tool"), "read_evidence", "tool_name"),
            ((2, "parts", 1, "text"), "text_content", "text_content"),
            ((2, "parts", 0, "state", "input"), "final_report", "tool_input"),
            ((1, "parts", 0, "state", "input"), "read_evidence", "tool_input"),
            ((1, "parts", 0, "state", "input", "filePath"), "read_evidence", "read_path"),
            ((1, "parts", 0, "state", "output"), "read_evidence", "read_output"),
        ]
        for path, stage, field in cases:
            messages = fixture()
            node = messages
            for key in path[:-1]: node = node[key]
            del node[path[-1]]
            with self.subTest(path=path):
                value = self.publication(messages)
                self.assertEqual(value["error_codes"], ["structured_message_field_missing"])
                self.assertIs(value["retryable"], False)
                expected = {"stage": stage, "field": field}
                if field == "read_path":
                    expected.update(read_status="completed", input_shape="empty")
                self.assertEqual(value["verification_diagnostics"], [{"protocol_failure": expected}])

    def test_pinned_failed_read_shape_needs_no_output_but_still_requires_recovery(self):
        # OpenCode1.18.17 ToolStateError has input/error/time but no output.
        from copy import deepcopy
        messages = fixture()
        recovered = deepcopy(messages[1])
        recovered["info"]["id"] = "recovered"
        recovered["parts"][0]["messageID"] = "recovered"
        state = messages[1]["parts"][0]["state"]
        state.update(status="error", error=PRIVATE, time={"start": 1, "end": 2})
        del state["output"]
        with self.assertRaisesRegex(DRIVER["EvidenceFailure"], "structured_read_error"):
            evaluate(messages)
        messages.insert(2, recovered)
        self.assertEqual(evaluate(messages), {"status": "failed", "passed": False, "critical_issues": 0})

    def test_missing_field_diagnostic_publication_rejects_unknown_keys_and_labels(self):
        for shape in ({"stage": PRIVATE, "field": "read_path"},
                      {"stage": "read_evidence", "field": PRIVATE},
                      {"stage": "read_evidence", "field": "read_path", PRIVATE: PRIVATE},
                      {"stage": [PRIVATE], "field": "read_path"}):
            wire = json.dumps({"type": "error", "error": {"name": "StructuredOutputError", "data": {
                "code": "structured_message_field_missing", "isRetryable": False, "protocolFailure": shape}}})
            value = self.cli(wire)
            self.assertNotIn("verification_diagnostics", value)
            self.assertIs(value["retryable"], False)
        wire = json.dumps({"type": "error", "error": {"name": "StructuredOutputError", "data": {
            "code": "rate_limit_exceeded", "protocolFailure": {"stage": "read_evidence", "field": "read_path"}}}})
        self.assertNotIn("verification_diagnostics", self.cli(wire))

        for key in (PRIVATE, {PRIVATE: PRIVATE}):
            def unexpected(*args):
                args[-2]["stage"] = PRIVATE
                raise KeyError(key)
            with patch.dict(DRIVER["checked"].__globals__, checked_fields=unexpected):
                value = self.publication(fixture())
            self.assertEqual(value["verification_diagnostics"], [{"protocol_failure": {"stage": "unknown", "field": "other"}}])

    def test_publication_rejects_forged_diagnostic_fields_and_wrong_error_codes(self):
        valid = DRIVER["tool_diagnostics"]({"tool": "grounding_fragment", "state": {"error": "opaque", "input": {"uuid": WORKSPACE}}})
        cases = [{"toolFailure": {**valid["toolFailure"], PRIVATE: PRIVATE}},
                 {"toolFailure": {**valid["toolFailure"], "category": PRIVATE}},
                 {"toolFailure": {**valid["toolFailure"], "tool": [PRIVATE]}},
                 {"toolFailure": {**valid["toolFailure"], "error_truncated": PRIVATE}},
                 {"verdictShape": {"status_total": PRIVATE}}]
        for diagnostics in cases:
            event = {"type": "error", "error": {"name": "StructuredOutputError", "data": {
                "code": "structured_discovery_error", "isRetryable": False, **diagnostics}}}
            value = self.cli(json.dumps(event))
            self.assertNotIn("verification_diagnostics", value)
            self.assertIs(value["retryable"], False)
        event["error"]["data"] = {"code": "rate_limit_exceeded", "isRetryable": False, **valid}
        self.assertNotIn("verification_diagnostics", self.cli(json.dumps(event)))



    def test_pathless_read_never_recovers_from_an_unrelated_successful_read(self):
        from copy import deepcopy
        for status in ("error", "completed"):
            for args, shape in (({}, "empty"), ({PRIVATE: PRIVATE}, "missing_path"),
                                (None, "nonobject"), ([], "nonobject"),
                                ({"filePath": None}, "invalid_path"),
                                ({"filePath": " "}, "invalid_path")):
                messages = fixture()
                call = messages[1]["parts"][0]
                call["state"].update(status=status, input=args)
                call["state"].pop("output", None)
                # Even a later genuine approved file read cannot identify the
                # unknown failed target. No path is synthesized or credited.
                good = deepcopy(fixture()[1])
                good["info"]["id"] = "recovery"
                good["parts"][0].update(id="recovery_tool", messageID="recovery")
                messages.insert(2, good)
                result = self.publication(messages)
                self.assertIs(result["retryable"], False)
                self.assertEqual(result["verification_diagnostics"], [{"protocol_failure": {
                    "stage": "read_evidence", "field": "read_path",
                    "read_status": status, "input_shape": shape}}])
        # Malicious labels/extra values cannot cross the second allowlist.
        for key in ("read_status", "input_shape"):
            shape = {"stage": "read_evidence", "field": "read_path",
                     "read_status": "error", "input_shape": "empty"}
            shape[key] = PRIVATE
            result = self.cli(json.dumps({"type": "error", "error": {"name": "StructuredOutputError",
                "data": {"code": "structured_message_field_missing", "isRetryable": False,
                         "protocolFailure": shape}}}))
            self.assertNotIn("verification_diagnostics", result)

    def test_action_prompt_documents_pinned_read_schema_without_acceptance_changes(self):
        source = (ROOT / "scripts/opencode-structured.py").read_text()
        self.assertIn("requires JSON arguments with filePath", source)
        self.assertIn("Use filePath, not path, paths, filename", source)
        self.assertIn("directory listings do not count as inspection", source)


if __name__ == "__main__": unittest.main()
