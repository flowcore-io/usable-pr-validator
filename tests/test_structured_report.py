"""Synthetic protocol, privacy, verification and verdict regressions."""

from copy import deepcopy
import io
import json
import os
from pathlib import Path
import runpy
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
DRIVER = runpy.run_path(str(ROOT / "scripts/opencode-structured.py"))
PARSE = runpy.run_path(str(ROOT / "scripts/parse-validation-report.py"))["parse_report"]
REPORT = "# PR Validation Report\n\n## Validation Outcome\n- **Status**: FAIL\n- **Critical Issues**: 0"
CANARY = "PRIVATE_PROVIDER_CANARY"


def fixture(report=REPORT):
    def assistant(key, tool, args):
        info = {"sessionID": "s", "id": key, "parentID": "user", "role": "assistant",
                "time": {"completed": 1}, "finish": "tool-calls", "providerID": "p", "modelID": "m"}
        part = {"id": key + "_tool", "messageID": key, "sessionID": "s", "type": "tool", "tool": tool,
                "state": {"status": "completed", "input": args, "output": "1: " + CANARY}}
        return {"info": info, "parts": [part]}

    final = assistant("last", "StructuredOutput", {"report": report})
    final["info"]["structured"] = {"report": report, "completion": "complete", "incompleteReason": "none", "criticalFindings": []}
    match = re.search(r"Critical Issues\*\*: ([0-9]+)", report)
    if match and int(match[1]):
        final["info"]["structured"]["report"] += "\nsample.txt:1\n"
        final["info"]["structured"]["criticalFindings"] = [
            {"path": "sample.txt", "line": 1, "triggerPath": "sample.txt", "triggerLine": 1, "triggerKind": "added_modified",
             "causalPath": "Changed caller exposes the inspected unsafe operation"} for _ in range(int(match[1]))]
    final["parts"][0]["state"]["input"] = final["info"]["structured"]
    final["parts"].append({"id": "narration", "messageID": "last", "sessionID": "s",
                           "type": "text", "text": "I finished inspecting the fixture."})
    return [{"info": {"role": "user", "id": "user", "sessionID": "s"},
             "parts": [{"id": "prompt", "messageID": "user", "sessionID": "s", "type": "text"}]},
            assistant("first", "read", {"filePath": "sample.txt"}), final]


def evaluate(messages):
    report = DRIVER["checked"](messages, "s", "p", "m", {"sample.txt"}, {"sample.txt"}, changes={"sample.txt": [(1, 1, "added_modified")]})
    return PARSE(report)


class StructuredTests(unittest.TestCase):
    def test_missing_terminal_structured_field_with_tools_is_incomplete_not_keyerror(self):
        for tool in ("read", "StructuredOutput", "grounding_fragment"):
            messages = fixture()
            del messages[-1]["info"]["structured"]
            messages[-1]["parts"][0]["tool"] = tool
            with self.assertRaises(DRIVER["IncompleteReport"]):
                evaluate(messages)

    def test_missing_protocol_fields_fail_closed_without_disclosing_field_names(self):
        for location, key in ((0, "id"), (1, "providerID"), (2, "time")):
            messages = fixture()
            del messages[location]["info"][key]
            with self.assertRaisesRegex(DRIVER["EvidenceFailure"], "^structured_message_field_missing$"):
                evaluate(messages)
        messages = fixture()
        messages[1]["parts"][0]["state"]["input"] = {CANARY: CANARY}
        with self.assertRaisesRegex(DRIVER["EvidenceFailure"], "^structured_message_field_missing$"):
            evaluate(messages)

    def test_missing_terminal_does_not_clear_failed_reads_or_accept_malformed_output(self):
        messages = fixture()
        messages[1]["parts"][0]["state"]["status"] = "error"
        del messages[-1]["info"]["structured"]
        with self.assertRaisesRegex(DRIVER["EvidenceFailure"], "structured_read_error"):
            evaluate(messages)
        for tool, status, code in (("read", "error", "structured_read_error"),
                                   ("bash", "completed", "structured_tool_unapproved")):
            messages = fixture()
            del messages[-1]["info"]["structured"]
            messages[-1]["parts"][0].update(tool=tool)
            messages[-1]["parts"][0]["state"]["status"] = status
            with self.assertRaisesRegex(DRIVER["EvidenceFailure"], code):
                evaluate(messages)
        for value in (None, {}, {"report": 1}):
            messages = fixture()
            messages[-1]["info"]["structured"] = value
            with self.assertRaisesRegex(DRIVER["EvidenceFailure"], "structured_final_object"):
                evaluate(messages)

    def test_failed_id_provenance_distinguishes_structured_fields_from_text(self):
        from contextlib import redirect_stderr
        identity = "11111111-1111-4111-8111-111111111111"
        workspace = "22222222-2222-4222-8222-222222222222"
        cases = [
            ({"fragments": [{"fragmentId": identity, "workspaceId": workspace, "provenance": {"source": "graph"}}]},
             {"origin": "returned_fragment", "source": "graph", "workspace_match": True}),
            ({"fragments": [{"id": identity, "workspaceId": identity}]},
             {"origin": "returned_fragment", "source": "unknown", "workspace_match": False}),
            ({"fragments": [{"provenance": {"path": [{"fragmentId": identity}]}}]},
             {"origin": "nested_reference", "source": "unknown", "workspace_match": None}),
            ({"fragments": [{"fromFragmentId": identity, "toFragmentId": identity}]},
             {"origin": "nested_reference", "source": "unknown", "workspace_match": None}),
            ({"fragments": [{"fragmentTypeId": identity}]},
             {"origin": "metadata_id", "source": "unknown", "workspace_match": None}),
            ({"fragments": [{"fragmentType": {"id": identity}}]},
             {"origin": "metadata_id", "source": "unknown", "workspace_match": None}),
            ({"fragments": [{"summary": identity, "title": CANARY}]},
             {"origin": "search_text", "source": "unknown", "workspace_match": None}),
            ({"id": identity},
             {"origin": "search_text", "source": "unknown", "workspace_match": None}),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger"
            ledger.write_text(json.dumps({"fragment_id": identity, "status": "failed"}) + "\n")
            with patch.dict(os.environ, {"USABLE_GROUNDING_LEDGER": str(ledger), "WORKSPACE_ID": workspace}):
                for payload, expected in cases:
                    for wrapper in (payload, {"structuredContent": payload}, {"content": [{"type": "text", "text": json.dumps(payload)}]}):
                        part = {"tool": "usable_agentic-search-fragments", "state": {"output": json.dumps(wrapper)}}
                        output = io.StringIO()
                        with redirect_stderr(output):
                            DRIVER["discovery_diagnostics"]({"m": {"p": part}})
                        self.assertIn(expected, json.loads(output.getvalue().split(": ", 1)[1]))
                        self.assertNotIn(identity, output.getvalue())
                        self.assertNotIn(workspace, output.getvalue())
                        self.assertNotIn(CANARY, output.getvalue())

                output = io.StringIO()
                oversized = json.dumps({"fragments": [{"id": identity, "summary": "x" * (1024 * 1024)}]})
                with redirect_stderr(output):
                    DRIVER["discovery_diagnostics"]({"m": {"p": {"tool": "usable_search-memory-fragments", "state": {"output": oversized}}}})
                self.assertEqual(json.loads(output.getvalue().split(": ", 1)[1]),
                                 [{"origin": "diagnostic_limit", "source": "unknown", "workspace_match": None},
                                  {"origin": "unmatched", "source": "unknown", "workspace_match": None}])

    def test_plain_search_and_grounding_text_presence_is_private_and_not_result_evidence(self):
        from contextlib import redirect_stderr
        identity = "a03af556-b85c-4073-8383-08ea7b2b3b8d"
        with tempfile.TemporaryDirectory() as tmp:
            ledger, grounding = Path(tmp) / "ledger", Path(tmp) / "grounding"
            ledger.write_text(json.dumps({"fragment_id": identity.upper(), "status": "failed", "error": "http_403"}) + "\n")
            env = {"USABLE_GROUNDING_LEDGER": str(ledger), "USABLE_REQUIRED_GROUNDING_FILE": str(grounding)}
            with patch.dict(os.environ, env):
                for case, expected in [("search", "search_text"), ("grounding", "required_grounding_text"),
                                       ("absent", "unmatched"), ("missing", "unmatched"), ("oversized", "unmatched")]:
                    grounding.write_text(CANARY + (" " + identity.upper() if case == "grounding" else ""))
                    if case == "missing":
                        grounding.unlink()
                    elif case == "oversized":
                        grounding.write_text(identity + "x" * (1024 * 1024))
                    part = {"tool": "usable_search-memory-fragments", "state": {
                        "output": CANARY + (" ID: " + identity.upper() if case == "search" else "")}}
                    output = io.StringIO()
                    with redirect_stderr(output):
                        DRIVER["discovery_diagnostics"]({"m": {"p": part}})
                    values = [{"origin": expected, "source": "unknown", "workspace_match": None}]
                    if case == "oversized":
                        values.insert(0, {"origin": "diagnostic_limit", "source": "unknown", "workspace_match": None})
                    self.assertEqual(json.loads(output.getvalue().split(": ", 1)[1]), values)
                    self.assertNotIn(identity, output.getvalue().lower())
                    self.assertNotIn(CANARY, output.getvalue())
                    self.assertEqual(json.loads(ledger.read_text())["status"], "failed")

    def test_provider_exception_keeps_discovery_diagnostics_and_original_failure(self):
        from contextlib import redirect_stderr
        with patch.dict(DRIVER["collect"].__globals__, discovery_diagnostics=lambda *_: print("safe", file=sys.stderr)):
            output = io.StringIO()
            stream = io.BytesIO(b'data: {"type":"session.error","properties":{"sessionID":"s","error":{"name":"APIError"}}}\n')
            with redirect_stderr(output), self.assertRaises(DRIVER["ProviderFailure"]):
                DRIVER["collect"](stream, "s")
            self.assertEqual(output.getvalue(), "safe\n")

    def test_denied_read_context_sources_are_private_bounded_and_not_evidence(self):
        from contextlib import redirect_stderr
        identity = "11111111-1111-4111-8111-111111111111"
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger"
            original = json.dumps({"fragment_id": identity, "status": "failed", "error": "http_403"}) + "\n"
            ledger.write_text(original)
            with patch.dict(os.environ, {"USABLE_GROUNDING_LEDGER": str(ledger)}):
                for source, expected in (("prompt", "prompt_text"), ("read", "read_text"),
                                         ("grounding_fragment", "grounding_text"), ("input", "unmatched"),
                                         ("error", "unmatched"), ("oversized", "unmatched"),
                                         ("budget", "unmatched"), ("workspace", "metadata_id")):
                    prompt = CANARY + ("_" + identity.upper() + "_suffix" if source == "prompt" else "")
                    state = {"status": "completed", "input": {"uuid": identity},
                             "output": CANARY + ("_" + identity.upper() + "_suffix" if source in ("read", "grounding_fragment", "error") else "")}
                    part = {"tool": "grounding_fragment" if source == "grounding_fragment" else "read", "state": state}
                    parts = {"m": {"p": part}}
                    if source == "error":
                        state["status"] = "error"
                    elif source == "oversized":
                        prompt = identity + " " + "x" * (1024 * 1024)
                    elif source == "budget":
                        prompt = ""
                        parts = {"m": {str(i): {"tool": "read", "state": {"status": "completed",
                            "output": "x" * (1024 * 1024) if i < 4 else identity}} for i in range(5)}}
                    output = io.StringIO()
                    with patch.dict(os.environ, WORKSPACE_ID=identity if source == "workspace" else ""), redirect_stderr(output):
                        DRIVER["discovery_diagnostics"](parts, prompt)
                    values = json.loads(output.getvalue().split(": ", 1)[1])
                    self.assertIn({"origin": expected, "source": "unknown",
                                   "workspace_match": True if source == "workspace" else None}, values)
                    self.assertEqual(any(v["origin"] == "diagnostic_limit" for v in values), source in ("oversized", "budget"))
                    self.assertNotIn(identity, output.getvalue().lower())
                    self.assertNotIn(CANARY, output.getvalue())
                    self.assertEqual(ledger.read_text(), original)

    def test_interrupted_collector_compares_the_original_prompt_privately(self):
        from contextlib import redirect_stderr
        identity = "11111111-1111-4111-8111-111111111111"
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger"
            ledger.write_text(json.dumps({"fragment_id": identity, "status": "failed"}) + "\n")
            output = io.StringIO()
            with patch.dict(os.environ, USABLE_GROUNDING_LEDGER=str(ledger)), redirect_stderr(output), \
                    self.assertRaises(DRIVER["ProviderFailure"]):
                DRIVER["collect"](io.BytesIO(b'data: {"type":"session.error","properties":{"sessionID":"s","error":{}}}\n'),
                                  "s", CANARY + " " + identity)
            self.assertEqual(json.loads(output.getvalue().split(": ", 1)[1]),
                             [{"origin": "prompt_text", "source": "unknown", "workspace_match": None}])
            self.assertNotIn(CANARY, output.getvalue())
            self.assertNotIn(identity, output.getvalue())

    def test_failed_read_requires_later_nonempty_read_of_same_approved_file(self):
        for recovery in ("same", "empty", "other", "none", "unapproved"):
            messages = fixture()
            failed = deepcopy(messages[1])
            failed["info"]["id"] = "failed"
            failed["parts"][0].update(id="failed_tool", messageID="failed")
            failed["parts"][0]["state"] = {"status": "error", "input": {"filePath": "sample.txt"}, "error": CANARY}
            messages.insert(1, failed)
            if recovery == "empty":
                messages[2]["parts"][0]["state"]["output"] = ""
            elif recovery == "other":
                messages[2]["parts"][0]["state"]["input"]["filePath"] = "other.txt"
            elif recovery == "none":
                messages.pop(2)
            elif recovery == "unapproved":
                failed["parts"][0]["state"]["input"]["filePath"] = "../private.txt"
            with self.subTest(recovery=recovery):
                if recovery == "same":
                    self.assertEqual(evaluate(messages)["status"], "failed")
                else:
                    with self.assertRaises(ValueError):
                        DRIVER["checked"](messages, "s", "p", "m", {"sample.txt", "other.txt"}, {"sample.txt"})

    def test_missing_candidate_is_not_evidence_or_an_approved_read(self):
        for case in ("recovered", "only-missing", "existing", "completed", "output",
                     "directory", "directory-only", "directory-output", "directory-completed"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                messages = fixture()
                failed = deepcopy(messages[1])
                failed["info"]["id"] = "missing"
                failed["parts"][0].update(id="missing_tool", messageID="missing")
                state = {"status": "error", "input": {"filePath": "missing.txt"}, "error": CANARY}
                failed["parts"][0]["state"] = state
                messages.insert(1, failed)
                if case.startswith("directory"):
                    Path(tmp, "missing.txt").mkdir()
                    if case == "directory-only":
                        messages.pop(2)
                    elif case == "directory-output":
                        state["output"] = CANARY
                    elif case == "directory-completed":
                        state.update(status="completed", output="1: " + CANARY)
                if case == "only-missing":
                    messages.pop(2)
                elif case == "existing":
                    Path(tmp, "missing.txt").write_text(CANARY)
                elif case == "completed":
                    state.update(status="completed", output="1: " + CANARY)
                elif case == "output":
                    state["output"] = CANARY
                check = lambda: DRIVER["checked"](messages, "s", "p", "m", {"sample.txt"}, {"sample.txt"}, Path(tmp))
                if case in ("recovered", "directory"):
                    self.assertEqual(check(), REPORT)
                else:
                    with self.assertRaises(ValueError):
                        check()

    def test_rejection_codes_are_content_free_and_non_retryable(self):
        summarize = runpy.run_path(str(ROOT / "scripts/summarize-provider-error.py"))
        cases = []
        messages = fixture()
        messages[1]["parts"][0]["state"]["input"]["filePath"] = CANARY
        cases.append((messages, "structured_path_missing_completed"))
        messages = fixture()
        messages[1]["info"]["modelID"] = CANARY
        cases.append((messages, "structured_turn_identity"))
        for tool, status, code in [("read", "error", "structured_read_error"),
                                   ("grounding_fragment", "error", "structured_discovery_error"),
                                   ("StructuredOutput", "error", "structured_report_error"),
                                   (CANARY, "error", "structured_other_error"),
                                   ("read", "running", "structured_tool_incomplete")]:
            messages = fixture()
            messages[1]["parts"][0]["tool"] = tool
            messages[1]["parts"][0]["state"].update(status=status, error=CANARY)
            cases.append((messages, code))
        messages = fixture()
        messages[-1]["parts"][-1]["text"] = "FAIL " + CANARY
        cases.append((messages, "structured_competing_prose"))
        for messages, code in cases:
            with self.subTest(code=code), self.assertRaises(DRIVER["EvidenceFailure"]) as caught:
                evaluate(messages)
            self.assertEqual(caught.exception.args, (code,))
            self.assertIn(code, summarize["ALLOWED_ERROR_CODES"])
            self.assertNotIn(CANARY, str(caught.exception))

    def test_outcomes_and_narration(self):
        for verdict, count in [("PASS", 0), ("FAIL", 0), ("FAIL", 7)]:
            report = REPORT.replace("FAIL", verdict)[:-1] + str(count)
            with self.subTest(verdict=verdict, count=count):
                self.assertEqual(evaluate(fixture(report)), {
                    "status": "passed" if verdict == "PASS" else "failed",
                    "passed": verdict == "PASS", "critical_issues": count})

    def test_verdict_field_subcodes_preserve_the_exact_acceptance_gate(self):
        from itertools import product
        summarize = runpy.run_path(str(ROOT / "scripts/summarize-provider-error.py"))["summarize"]
        for counts in product(range(3), repeat=4):
            report = "# PR Validation Report\n## Validation Outcome\n" + "".join(
                ("- **" + field + "**: " + value + "\n") * count
                for field, value, count in zip(("Status", "Critical Issues", "Verdict", "Outcome"),
                                               ("FAIL", "0", CANARY, CANARY), counts))
            messages = fixture(report)
            if counts == (1, 1, 0, 0):
                self.assertEqual(evaluate(messages)["status"], "failed")
                continue
            if counts[0] != 1:
                code = "structured_verdict_status_" + ("missing" if counts[0] == 0 else "duplicate")
            elif counts[1] != 1:
                code = "structured_verdict_critical_" + ("missing" if counts[1] == 0 else "duplicate")
            else:
                code = "structured_verdict_fields_extra"
            with self.subTest(counts=counts), self.assertRaises(DRIVER["EvidenceFailure"]) as caught:
                evaluate(messages)
            self.assertEqual(str(caught.exception), code)
            metadata = summarize("opencode", json.dumps({"type": "error", "error": {
                "name": "StructuredOutputError", "data": {"code": code, "isRetryable": False}}}), "")
            self.assertEqual(metadata["error_codes"], [code])
            self.assertFalse(metadata["retryable"])
            self.assertNotIn(CANARY, json.dumps(metadata))

    def test_bad_report_still_rejected_inside_tool(self):
        for report in ("", "Unexpected intro.\n" + REPORT, REPORT + "\n" + REPORT,
                       REPORT[:-1], REPORT.replace("FAIL", "PASS")[:-1] + "1",
                       REPORT.replace("FAIL", "UNKNOWN"), REPORT + "\n- **Status**: PASS",
                       REPORT + "\n## Validation Outcome", REPORT.replace("0", "1001"),
                       REPORT.replace("## Validation Outcome", "- **Status**: FAIL\n## Validation Outcome")
                       .replace("Status**: FAIL\n- **Critical", "Status**: PASS\n- **Critical"),
                       REPORT.replace("FAIL", "PASS").replace("## Validation Outcome",
                           "## Summary\n**Verdict**: FAIL\n## Validation Outcome"),
                       REPORT + "\n## Appendix\n- **Critical Issues**: 5"):
            with self.subTest(report=report), self.assertRaises(ValueError):
                evaluate(fixture(report))

    def test_invalid_or_uninspected_sessions_fail_closed(self):
        for case in ("session", "parent", "model", "provider", "part", "mixed", "no-read", "directory",
                     "empty", "wrong-file", "tool-error", "pending", "duplicate", "mismatch", "no-tool",
                     "competing", "earlier", "error", "unfinished", "length", "content-filter", "extra", "unexpected", "unapproved"):
            messages = fixture()
            first, final = messages[1:]
            info, parts = final["info"], final["parts"]
            read = first["parts"][0]["state"]
            if case == "session": info["sessionID"] = "other"
            if case == "parent": info["parentID"] = "other"
            if case == "model": info["modelID"] = "other"
            if case == "provider": info["providerID"] = "other"
            if case == "part": parts[0]["messageID"] = "earlier"
            if case == "mixed": parts[0]["sessionID"] = "other"
            if case == "no-read": messages.pop(1)
            if case == "directory": read["input"]["filePath"] = "."
            if case == "empty": read["output"] = "<content>\n</content>"
            if case == "wrong-file": read["input"]["filePath"] = "other"
            if case == "tool-error": read["status"] = "error"
            if case == "pending": parts[0]["state"]["status"] = "running"
            if case == "duplicate": parts.append(deepcopy(parts[0]))
            if case == "mismatch": parts[0]["state"]["input"]["report"] = "different"
            if case == "no-tool": parts.pop(0)
            if case == "competing": parts[1]["text"] = "Status: PASS"
            if case == "earlier": first["parts"][0]["tool"] = "StructuredOutput"
            if case == "error": info["error"] = {"name": "ContextOverflowError"}
            if case == "unfinished": info["time"]["completed"] = None
            if case in ("length", "content-filter"): info["finish"] = case
            if case in ("unexpected", "unapproved"):
                extra = deepcopy(first["parts"][0])
                extra["id"] = "extra"
                extra["tool"] = "bash" if case == "unexpected" else "read"
                extra["state"]["input"]["filePath"] = "untracked"
                first["parts"].append(extra)
            if case == "extra": info["structured"]["extra"] = "ignored?"
            with self.subTest(case=case), self.assertRaises(ValueError):
                evaluate(messages)

    def test_event_stream_requires_idle_and_latest_state(self):
        def event(kind, **props):
            return b"data: " + json.dumps({"type": kind, "properties": {
                "sessionID": "s", **props}}).encode() + b"\n\n"

        events = []
        for message in fixture():
            events.append(event("message.updated", info=message["info"]))
            for part in message["parts"]:
                events.append(event("message.part.updated", part={**part, "state": {"status": "running"}}))
                events.append(event("message.part.updated", part=part))
        stream = b"".join(events)
        collect = DRIVER["collect"]
        self.assertFalse(evaluate(collect(io.BytesIO(stream + event("session.idle")), "s"))["passed"])
        for suffix in (b"", b"data: {", event("session.idle", sessionID="other")):
            with self.assertRaises(ValueError):
                collect(io.BytesIO(stream + suffix), "s")
        with self.assertRaises(DRIVER["ProviderFailure"]):
            collect(io.BytesIO(event("session.error", error={"name": "APIError"})), "s")

    def test_fragment_tool_never_interprets_shell_and_failed_read_marks_ledger(self):
        with tempfile.TemporaryDirectory() as tmp:
            ledger = Path(tmp) / "ledger"
            request = {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {
                "name": "fragment", "arguments": {"uuid": "x; touch SHOULD_NOT_EXIST"}}}
            result = subprocess.run([sys.executable, "-I", str(ROOT / "scripts/fragment-tool.py")],
                                    input=json.dumps(request) + "\n", text=True, capture_output=True, check=True,
                                    cwd=tmp, env={"USABLE_GROUNDING_LEDGER": str(ledger)})
            self.assertTrue(json.loads(result.stdout)["result"]["isError"])
            self.assertEqual(json.loads(ledger.read_text())["status"], "failed")
            self.assertFalse((Path(tmp) / "SHOULD_NOT_EXIST").exists())

    def test_checkout_requires_exact_clean_comparison(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {}):
            old = Path.cwd()
            try:
                os.chdir(tmp)
                git = DRIVER["git"]
                git("init", "-q")
                git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-qm", "base")
                Path("sample.txt").write_text("fixture")
                Path(".env").write_text(CANARY)
                Path("link").symlink_to("sample.txt")
                Path("star*").write_text(CANARY)
                Path("question?").write_text(CANARY)
                routes = {"apps/web/src/app/services/[serviceId]/page.tsx",
                          "apps/web/src/app/api/services/[serviceId]/costs/route.ts"}
                for name in routes:
                    path = Path(name)
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text("fixture")
                git("add", "-f", ".")
                git("-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-qm", "head")
                for name, rev in (("BASE_BRANCH", "HEAD^"), ("HEAD_BRANCH", "HEAD")):
                    sha = git("rev-parse", rev)
                    os.environ[name] = sha
                    git("update-ref", "refs/remotes/origin/" + sha, sha)
                Path("untracked").write_text(CANARY)
                allowed = {"sample.txt"} | routes
                self.assertEqual(DRIVER["checkout"]()[2:], (allowed, allowed))
                alias = "apps\\web\\src\\app\\services\\[serviceId]\\page.tsx"
                Path(alias).write_text(CANARY)
                scratch = Path(tmp) / "private"
                scratch.mkdir()
                popen = subprocess.Popen
                def launch(args, **kwargs):
                    if args[0] == "git":
                        return popen(args, **kwargs)
                    raise OSError("stop before server")
                with patch.object(subprocess, "Popen", side_effect=launch) as server:
                    diagnostic = {}
                    with self.assertRaisesRegex(OSError, "stop before server"):
                        DRIVER["run"]({"mcp": {}}, "p", "m", "fixture", scratch, diagnostic)
                self.assertEqual(diagnostic, {"phase": "startup"})
                snapshot = scratch / "completion-0" / "repository"
                self.assertEqual(server.call_args.kwargs["cwd"], snapshot)
                copied = {str(path.relative_to(snapshot)) for path in snapshot.rglob("*")
                          if path.is_file() and ".git" not in path.relative_to(snapshot).parts}
                self.assertEqual(copied, allowed)
                for name in allowed:
                    self.assertEqual((snapshot / name).read_bytes(), b"fixture")
                with patch.dict(os.environ, HEAD_BRANCH="wrong"), self.assertRaises(ValueError):
                    DRIVER["checkout"]()
                Path("sample.txt").write_text("dirty")
                with self.assertRaises(ValueError):
                    DRIVER["checkout"]()
            finally:
                os.chdir(old)

    def test_local_and_provider_failure_retry_policy(self):
        main = DRIVER["main"]
        for failure, retry in [
            (ValueError(CANARY), False), (OSError(CANARY), False),
            (DRIVER["EvidenceFailure"]("structured_permission_denied"), False),
            (DRIVER["IncompleteReport"](), True),
            (DRIVER["ProviderFailure"]({"name": "StructuredOutputError", "data": {"isRetryable": False}}), False),
            (DRIVER["ProviderFailure"]({"name": "StructuredOutputError", "data": {}}), True),
            (DRIVER["ProviderFailure"]({"name": "APIError", "data": {"statusCode": 400, "isRetryable": False}}), False),
        ]:
            with self.subTest(failure=failure), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(sys, "argv", ["test", "p", "m", tmp]), \
                    patch.object(sys, "stdin", io.StringIO("prompt")), \
                    patch.object(sys, "stdout", io.StringIO()) as output, \
                    patch.object(Path, "read_text", return_value="{}"), \
                    patch.dict(main.__globals__, run=lambda *_: (_ for _ in ()).throw(failure)):
                self.assertEqual(main(), 1)
                self.assertNotIn(CANARY, output.getvalue())
                self.assertIs(json.loads(output.getvalue())["error"]["data"]["isRetryable"], retry)

    def test_local_failure_diagnostics_keep_private_shapes_and_messages_terminal(self):
        main = DRIVER["main"]
        summarize = runpy.run_path(str(ROOT / "scripts/summarize-provider-error.py"))["summarize"]
        for failure, kind in [(KeyError(CANARY), "key"), (OSError(CANARY), "io"),
                              (json.JSONDecodeError(CANARY, CANARY, 0), "json"),
                              (RuntimeError(CANARY), "other")]:
            def fail(*args):
                args[-1]["phase"] = "verify"
                raise failure
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp, \
                    patch.object(sys, "argv", ["test", "p", "m", tmp]), \
                    patch.object(sys, "stdin", io.StringIO(CANARY)), \
                    patch.object(sys, "stdout", io.StringIO()) as output, \
                    patch.object(sys, "stderr", io.StringIO()) as errors, \
                    patch.object(Path, "read_text", return_value="{}"), \
                    patch.dict(main.__globals__, run=fail):
                self.assertEqual(main(), 1)
                self.assertEqual(errors.getvalue(), "")
                self.assertNotIn(CANARY, output.getvalue())
                metadata = summarize("opencode", output.getvalue(), "")
                self.assertEqual(metadata["error_codes"], ["structured_local_failure"])
                self.assertEqual(metadata["local_failure_phases"], ["verify"])
                self.assertEqual(metadata["local_failure_kinds"], [kind])
                self.assertFalse(metadata["retryable"])
                self.assertNotIn(CANARY, json.dumps(metadata))

    def test_local_failure_diagnostic_labels_are_allowlisted_at_publication(self):
        summarize = runpy.run_path(str(ROOT / "scripts/summarize-provider-error.py"))["summarize"]
        for value in (CANARY, {CANARY: CANARY}, [CANARY], 42):
            for code in ("structured_local_failure", "rate_limit_exceeded"):
                event = {"type": "error", "error": {"name": "StructuredOutputError", "data": {
                    "code": code, "isRetryable": False, "localPhase": value, "localKind": value}}}
                metadata = summarize("opencode", json.dumps(event), CANARY)
                self.assertNotIn(CANARY, json.dumps(metadata))
                if code == "structured_local_failure":
                    self.assertEqual(metadata["local_failure_phases"], ["unknown"])
                    self.assertEqual(metadata["local_failure_kinds"], ["unknown"])
                else:
                    self.assertNotIn("local_failure_phases", metadata)
                    self.assertNotIn("local_failure_kinds", metadata)
                self.assertFalse(metadata["retryable"])

    def test_structured_shell_policy(self):
        for case in ("fallback", "context", "context-unknown", "context-grounding", "terminal", "pending", "malformed", "bad-pass", "deadline",
                     "shape", "shape-exhausted", "shape-permission", "shape-mixed", "shape-no-fallback"):
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                recovered = case in ("fallback", "context", "context-unknown", "shape")
                root = Path(tmp)
                git = lambda *args: subprocess.run(["git", *args], cwd=root, check=True, capture_output=True)
                git("init", "-q")
                git("-c", "user.name=Test", "-c", "user.email=test@example.invalid",
                    "commit", "--allow-empty", "-qm", "base")
                git("branch", "feature")
                git("branch", "base")
                scripts = root / "scripts"
                scripts.mkdir()
                for script in (ROOT / "scripts").glob("*.py"):
                    if script.name != "opencode-structured.py":
                        (scripts / script.name).symlink_to(script)
                (scripts / "opencode-structured.py").write_text('''
import json, os, sys, time
with open("calls", "a") as out:
    print(sys.argv[1], sys.argv[2], file=out)
case = os.environ["CASE"]
if case == "deadline":
    time.sleep(30)
if case in ("pending", "malformed", "context-grounding"):
    with open(os.environ["USABLE_GROUNDING_LEDGER"], "a") as ledger:
        print("{" if case == "malformed" else json.dumps({"fragment_id": os.environ["ID"],
            "attempt_id": os.environ["ID"], "status": "pending"}), file=ledger)
if case == "bad-pass":
    print(os.environ["REPORT"].replace("FAIL", "PASS")[:-1] + "1")
    sys.exit(0)
if case.startswith("shape") and (sys.argv[2] == "primary" or case == "shape-exhausted"):
    for code in (["structured_verdict_status_duplicate", "structured_permission_denied"] if case == "shape-mixed"
                 else ["structured_permission_denied"] if case == "shape-permission"
                 else ["structured_verdict_status_duplicate"]):
        print(json.dumps({"type": "error", "error": {"name": "StructuredOutputError", "data": {
            "isRetryable": False, "code": code, "message": "PRIVATE_PROVIDER_CANARY"}}}))
    sys.exit(1)
if sys.argv[2] == "primary":
    data = {"message": "PRIVATE_PROVIDER_CANARY"}
    if case == "context-unknown":
        data["message"] = "provider returned error PRIVATE_PROVIDER_CANARY"
    else:
        data["isRetryable"] = case in ("fallback", "pending", "malformed", "context", "context-grounding")
    print(json.dumps({"type": "error", "error": {"name": "ContextOverflowError" if case.startswith("context") else "StructuredOutputError",
          "data": data}}))
    sys.exit(1)
print(os.environ["REPORT"])
''')
                uid = "a03af556-b85c-4073-8383-08ea7b2b3b8d"
                (root / "required").write_text(uid)
                (root / "ledger").write_text(json.dumps({"fragment_id": uid, "status": "success"}) + "\n")
                (root / "prompt").write_text("Inspect this synthetic fixture")
                private = root / "private"
                private.mkdir()
                env = dict(PATH=os.environ["PATH"], CASE=case, REPORT=REPORT, ID=uid,
                           ACTION_PATH=tmp, PROVIDER="opencode", OPENCODE_STRUCTURED_REPORT="true",
                           OPENCODE_PROVIDER="openrouter", OPENCODE_MODEL="primary",
                           FALLBACK_OPENCODE_PROVIDER="openrouter", FALLBACK_OPENCODE_MODEL="fallback",
                           MAX_RETRIES="2" if case.startswith("context") else "0", BASE_BRANCH="base", HEAD_BRANCH="feature", PR_NUMBER="1",
                           PR_TITLE="fixture", PR_AUTHOR="fixture", PR_URL="https://example.invalid",
                           PROMPT_FILE=str(root / "prompt"), PROMPT_OUTPUT_DIR=tmp, RUNNER_TEMP=str(private),
                           VALIDATION_REPORT_PATH=str(root / "report"), GITHUB_OUTPUT=str(root / "outputs"),
                           USABLE_REQUIRED_FRAGMENTS_FILE=str(root / "required"),
                           USABLE_REQUIRED_GROUNDING_FILE=str(root / "grounding"),
                           USABLE_GROUNDING_LEDGER=str(root / "ledger"))
                if case == "deadline":
                    import time
                    env["VALIDATION_DEADLINE_EPOCH"] = str(int(time.time()) + 3)
                if case == "shape-no-fallback":
                    env.pop("FALLBACK_OPENCODE_PROVIDER")
                    env.pop("FALLBACK_OPENCODE_MODEL")
                proc = subprocess.run(["bash", str(ROOT / "scripts/validate.sh")], cwd=root, env=env,
                                      text=True, capture_output=True, timeout=10)
                self.assertEqual(proc.returncode, 0 if recovered else 1, proc.stdout + proc.stderr)
                self.assertEqual(list(private.iterdir()), [])
                calls = (root / "calls").read_text().splitlines()
                self.assertEqual(calls, ["openrouter primary"] + (["openrouter fallback"] if recovered or case == "shape-exhausted" else []))
                outputs = (root / "outputs").read_text()
                self.assertIn("validation_passed=false", outputs)
                self.assertIn("validation_status=" + ("failed" if recovered else "error"), outputs)
                self.assertIn("grounding_status=" + ("incomplete" if case in ("pending", "malformed", "context-grounding") else "complete"),
                              outputs)
                self.assertNotIn(CANARY, proc.stdout + proc.stderr + outputs + (root / "report").read_text())
