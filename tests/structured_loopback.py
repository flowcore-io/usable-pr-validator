"""Explicit offline compatibility probe. Requires OpenCode 1.18.17 on PATH."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import signal
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
driver = runpy.run_path(str(ROOT / "scripts/opencode-structured.py"))
parse = runpy.run_path(str(ROOT / "scripts/parse-validation-report.py"))["parse_report"]
REPORT = "# PR Validation Report\n\n## Validation Outcome\n- **Status**: FAIL\n- **Critical Issues**: 0"
MODELS = ["anthropic/claude-haiku-4.5", "openai/gpt-5-mini"]


class Fixture(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        tools = {tool["function"]["name"]: tool["function"]["parameters"] for tool in body.get("tools", [])}
        message = {"role": "assistant", "content": "Separate narration."}
        if tools and self.server.reject:
            self.send_response(400)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"error": {"code": 400,
                "message": "invalid schema for function PRIVATE_API_CANARY"}}).encode())
            return
        if tools:
            seen.append((body["model"], tools, body.get("tool_choice")))
            tool_replies = sum(m["role"] == "tool" for m in body["messages"])
            recover = getattr(self.server, "recover_read", False)
            read = tool_replies < (2 if recover else 1)
            if read and getattr(self.server,"skip_reads",0):
                self.server.skip_reads -= 1
                read = False
            name = "read" if read else "StructuredOutput"
            args = {"filePath": self.server.target} if read else {"report": self.server.report, "completion": "complete", "incompleteReason": "none", "criticalFindings": getattr(self.server, "findings", [])}
            if not read and getattr(self.server, "incomplete_reports", 0):
                self.server.incomplete_reports -= 1
                args.update(completion="incomplete", incompleteReason=getattr(self.server,"incomplete_reason","inspection_pending"))
            if recover and read and tool_replies == 0:
                if recover == "missing":
                    args["filePath"] = "does-not-exist.txt"
                elif recover == "directory":
                    args["filePath"] = "apps/web/src/app/services"
                else:
                    args["offset"] = 10000
            if read and self.server.target == "fragment":
                name, args = "grounding_fragment", {"uuid": "invalid"}
            if read and self.server.target.startswith("usable_"):
                name, args = self.server.target, {"query": "test"}
            if self.server.catalog_only:
                assert "Use Usable search for discovery" not in json.dumps(body["messages"])
            if not read:
                replies.append(json.dumps([m["content"] for m in body["messages"] if m["role"] == "tool"]))
            message["tool_calls"] = [{"index": 0, "id": "call_" + name + str(tool_replies), "type": "function",
                                      "function": {"name": name, "arguments": json.dumps(args)}}]
        reason = "tool_calls" if tools else "stop"
        fields = dict(id="chatcmpl-fixture", model=body["model"], created=1800000000)
        usage = dict(prompt_tokens=100, completion_tokens=50, total_tokens=150)
        self.send_response(200)
        if body.get("stream"):
            self.send_header("Content-Type", "text/event-stream")
            self.end_headers()
            for delta, finish in [(message, None), ({}, reason)]:
                event = dict(**fields, object="chat.completion.chunk",
                             choices=[dict(index=0, delta=delta, finish_reason=finish)])
                if finish:
                    event["usage"] = usage
                self.wfile.write(("data: " + json.dumps(event) + "\n\n").encode())
            self.wfile.write(b"data: [DONE]\n\n")
        else:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(**fields, object="chat.completion",
                                             choices=[dict(index=0, message=message, finish_reason=reason)],
                                             usage=usage)).encode())


def timeout(*args):
    raise TimeoutError()


def mcp():
    # A noisy catalog with an unsupported schema must never reach either model.
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        if request["method"] == "tools/call":
            Path(sys.argv[2]).write_text("unexpected tool invocation")
            value = {"content": [{"type": "text", "text": "synthetic"}]}
        elif request["method"] == "initialize":
            value = {"protocolVersion": request["params"]["protocolVersion"], "capabilities": {"tools": {}},
                     "serverInfo": {"name": "synthetic", "version": "1"}}
        else:
            schema = {"type": "object", "required": ["query"], "properties": {"query": {"type": "string"}}}
            value = {"tools": [{"name": name, "inputSchema": schema}
                               for name in ("agentic-search-fragments", "search-memory-fragments")] +
                              [{"name": "unrelated", "inputSchema": {"type": "object",
                                "properties": {"broken": {"type": "array"}}}}]}
        print(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": value}), flush=True)


def probe(server):
    os.environ.update(NO_PROXY="127.0.0.1", HTTP_PROXY="http://127.0.0.1:1",
                      HTTPS_PROXY="http://127.0.0.1:1", DO_NOT_TRACK="1",
                      OPENCODE_DISABLE_MODELS_FETCH="true", OPENCODE_DISABLE_AUTOUPDATE="true")
    git = driver["git"]
    git("init", "-q")
    Path("legacy.ts").write_text("authorize();\nhandle();\n")
    git("add", "legacy.ts")
    git("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "-qm", "base")
    Path("legacy.ts").write_text("handle();\n")
    git("add", "legacy.ts")
    target = "apps/web/src/app/services/[serviceId]/page.tsx"
    Path(target).parent.mkdir(parents=True)
    Path(target).write_text("SYNTHETIC_READ_CANARY\n")
    git("add", "--", target)
    git("-c", "user.name=fixture", "-c", "user.email=fixture@example.invalid", "commit", "-qm", "head")
    for key, rev in (("BASE_BRANCH", "HEAD^"), ("HEAD_BRANCH", "HEAD")):
        sha = git("rev-parse", rev)
        os.environ[key] = sha
        git("update-ref", "refs/remotes/origin/" + sha, sha)
    endpoint = "http://127.0.0.1:%s/api/v1" % server.server_port
    server.report = REPORT
    server.catalog_only = False
    server.reject = False
    server.target = target
    Path("opencode.json").write_text("invalid project config must be ignored")
    Path("untracked.txt").write_text("DENIED_READ_CANARY")
    lookalike = target.replace("[serviceId]", "s")
    Path(lookalike).parent.mkdir(parents=True)
    Path(lookalike).write_text("DENIED_READ_CANARY")
    separator_lookalike = target.replace("/", "\\")
    Path(separator_lookalike).write_text("DENIED_READ_CANARY")
    os.environ["USABLE_GROUNDING_LEDGER"] = str(Path.cwd() / "ledger")
    Path("required").write_text("")
    os.environ["USABLE_REQUIRED_FRAGMENTS_FILE"] = str(Path.cwd() / "required")
    mcp_calls = Path.cwd() / "mcp-calls"
    for model in MODELS:
        replies.clear()
        seen.clear()
        config = {"mcp": {"usable": {"type": "local", "command": [
            sys.executable, "-I", str(ROOT / "tests/structured_loopback.py"), "mcp", str(mcp_calls)]}}, "autoupdate": False, "provider": {"openrouter": {
            "options": {"baseURL": endpoint, "apiKey": "fixture"},
            "models": {name: {"status": "active"} for name in MODELS}}}}
        with tempfile.TemporaryDirectory() as tmp:
            result = driver["run"](config, "openrouter", model, "Inspect " + target, Path(tmp))
        assert result == REPORT and parse(result)["status"] == "failed"
        assert len(seen) == 2
        assert len(replies) == 1 and "SYNTHETIC_READ_CANARY" in replies[0]
        for selected, tools, choice in seen:
            assert selected == model and choice == "required"
            assert set(tools) == {"read", "grounding_fragment", "StructuredOutput",
                                  "usable_search-memory-fragments", "usable_agentic-search-fragments"}, set(tools)
            for name, schema in tools.items():
                assert re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", name)
                assert schema["type"] == "object" and set(schema["required"]) <= set(schema["properties"])
            expected_format = driver["finding_format"](
                driver["changed_ranges"](git("diff", "--no-renames", "--unified=0", "HEAD~1...HEAD", "--")),
                driver["checkout"]()[2])
            assert tools["StructuredOutput"] == expected_format["schema"]
            advertised = tools["grounding_fragment"]
            expected = runpy.run_path(str(ROOT / "scripts/fragment-tool.py"))["TOOL"]["inputSchema"]
            assert advertised["required"] == ["uuid"]
            assert advertised["additionalProperties"] is False
            assert advertised["properties"]["uuid"] == expected["properties"]["uuid"]

        print(model, "verified read, schema and FAIL/0")
        # Real client must carry a valid critical manifest through StructuredOutput.
        server.report = REPORT[:-1] + "1\n" + target + ":1\n"
        server.findings = [{"path": target, "line": 1, "triggerPath": target, "triggerLine": 1, "triggerKind": "added_modified",
                            "causalPath": "The added synthetic caller exposes an unsafe operation"}]
        with tempfile.TemporaryDirectory() as tmp:
            result = driver["run"](config, "openrouter", model, "Inspect the changed fixture and report.", Path(tmp))
        assert parse(result)["critical_issues"] == 1
        # A touched file is insufficient: an uninspected/nonchanged line remains terminal.
        server.findings[0]["triggerLine"] = 2
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config, "openrouter", model, "Inspect the changed fixture and report.", Path(tmp))
        except driver["EvidenceFailure"] as exc:
            assert exc.args == ("structured_finding_uninspected",), exc.args
        else:
            raise AssertionError("Uninspected finding trigger accepted")
        server.target = "legacy.ts"
        server.report = REPORT[:-1] + "1\nlegacy.ts:1\n"
        server.findings = [{"path":"legacy.ts", "line":1, "triggerPath":"legacy.ts", "triggerLine":1,
                            "triggerKind":"deletion_boundary", "causalPath":"Removed authorization exposes the remaining handler"}]
        with tempfile.TemporaryDirectory() as tmp:
            result = driver["run"](config,"openrouter",model,"Inspect legacy.ts and report the removed authorization.",Path(tmp))
        assert parse(result)["critical_issues"] == 1
        server.target = target
        print(model, "verified deletion-only authorization finding remains blocking")
        server.report, server.findings = REPORT, []
        print(model, "verified critical provenance and rejected uninspected trigger")

        for recovery in ("offset", "missing", "directory"):
            replies.clear()
            server.recover_read = recovery
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    result = driver["run"](config, "openrouter", model, "Inspect " + target, Path(tmp))
                assert result == REPORT and parse(result)["status"] == "failed"
                recovered = json.loads(replies[-1])
                assert len(recovered) == 2
                assert ("10000" if recovery == "offset" else "prevents you from using this specific tool call") in str(recovered[0]) and "SYNTHETIC_READ_CANARY" not in str(recovered[0]), repr(recovered[0])
                assert "SYNTHETIC_READ_CANARY" in str(recovered[1])
            finally:
                server.recover_read = False
            print(model, "verified", recovery, "read recovery without changing FAIL/0")
    # These are real pinned-client sessions, but local synthetic model output.
    for model in MODELS:
        server.target, server.report = target, REPORT
        server.incomplete_reports = 1
        seen.clear()
        replies.clear()
        with tempfile.TemporaryDirectory() as tmp:
            result = driver["run"](config, "openrouter", model, "Inspect " + target, Path(tmp))
        assert result == REPORT and parse(result)["status"] == "failed"
        assert len(seen) == 4 and len(replies) == 2
        assert all("SYNTHETIC_READ_CANARY" in value for value in replies)
        print(model, "verified explicit incomplete then fresh complete FAIL/0")
        server.incomplete_reports = 2
        seen.clear()
        replies.clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config, "openrouter", model, "Inspect " + target, Path(tmp))
        except driver["EvidenceFailure"] as exc:
            assert exc.args == ("structured_review_incomplete",)
            assert len(seen) == 4 and len(replies) == 2
            assert exc.diagnostics == {"completionFailure": {
                "reason":"inspection_pending","attempts_used":2,"recovery_used":True}}
        else:
            raise AssertionError("Incomplete review accepted after exhaustion")
        print(model, "verified completion exhaustion remains terminal")
        server.incomplete_reports, server.incomplete_reason = 1, "budget_exhausted"
        seen.clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config,"openrouter",model,"Inspect " + target,Path(tmp))
        except driver["EvidenceFailure"] as exc:
            assert exc.args == ("structured_review_incomplete",)
            assert exc.diagnostics == {"completionFailure": {
                "reason":"budget_exhausted","attempts_used":1,"recovery_used":False}}
            assert len(seen) == 2
        else:
            raise AssertionError("Declared hard blocker accepted or retried")
        finally:
            server.incomplete_reason = "inspection_pending"
        print(model,"verified declared completion blocker differs from recovery exhaustion")

    server.incomplete_reports = 0
    for model in MODELS:
        server.target, server.report, server.findings = target, REPORT.replace("FAIL","PASS"), []
        server.skip_reads = 1
        seen.clear()
        with tempfile.TemporaryDirectory() as tmp:
            result=driver["run"](config,"openrouter",model,"Inspect " + target,Path(tmp))
        assert parse(result)["passed"] and len(seen)==3
        server.skip_reads = 2
        seen.clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config,"openrouter",model,"Inspect " + target,Path(tmp))
        except driver["EvidenceFailure"] as exc:
            assert exc.args == ("structured_review_incomplete",)
            assert exc.diagnostics == {"completionFailure":{
                "reason":"missing_changed_inspection","attempts_used":2,"recovery_used":True}}
            assert len(seen)==2
        else: raise AssertionError("No-read output accepted at exhaustion")
        for count in (0,1):
            server.report = REPORT[:-1]+str(count)+"\n"+target+":1\n"
            server.findings = ([{"path":target,"line":1,"triggerPath":target,"triggerLine":1,
                "triggerKind":"added_modified","causalPath":"Changed unsafe fixture"}] if count else [])
            server.skip_reads=1
            seen.clear()
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    driver["run"](config,"openrouter",model,"Inspect " + target,Path(tmp))
            except driver["EvidenceFailure"] as exc:
                assert exc.args == ("structured_read_or_final_missing",)
                assert len(seen)==1
            else: raise AssertionError("A complete FAIL finding was discarded")
        server.report,server.findings,server.skip_reads=REPORT,[],0
        print(model,"verified missing-inspection fresh read, shared exhaustion and terminal findings")
    for server.target in ("untracked.txt", lookalike, separator_lookalike,
                          str(Path.cwd() / separator_lookalike), "fragment"):
        replies.clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config, "openrouter", MODELS[1], "Inspect the fixture.", Path(tmp))
        except ValueError:
            assert "DENIED_READ_CANARY" not in "".join(replies)
            if server.target == "fragment":
                assert json.loads(Path("ledger").read_text())["status"] == "failed"
            print("Rejected unsupported evidence:", server.target)
        else:
            raise AssertionError("Uninspected report accepted")
    # The prior negative grounding test deliberately poisoned its invocation's
    # ledger. Start the independent catalog scenario with its own empty ledger;
    # never clear a ledger inside run() or completion recovery.
    Path("ledger").unlink(missing_ok=True)
    # Catalog-only sessions must expose both schemas but never run discovery.
    os.environ["OPENCODE_CATALOG_ONLY"] = "true"
    server.target = target
    catalog = "usable_search-memory-fragments usable_agentic-search-fragments"
    server.report = REPORT.replace("## Validation Outcome", catalog + "\n## Validation Outcome")
    server.catalog_only = True
    for model in MODELS:
        seen.clear()
        with tempfile.TemporaryDirectory() as tmp:
            result = driver["run"](config, "openrouter", model, "Inspect " + target, Path(tmp))
        assert result == server.report and len(seen) == 2
        for selected, tools, choice in seen:
            assert selected == model and choice == "required"
            assert set(tools) == {"read", "grounding_fragment", "StructuredOutput", *catalog.split()}
            for name in catalog.split():
                assert tools[name]["required"] == ["query"]
                assert tools[name]["properties"]["query"]["type"] == "string"
        assert not mcp_calls.exists()
    server.report = REPORT
    Path("ledger").unlink(missing_ok=True)
    for server.target in (target, "fragment", *catalog.split()):
        replies.clear()
        try:
            with tempfile.TemporaryDirectory() as tmp:
                driver["run"](config, "openrouter", MODELS[1], "Inspect " + target, Path(tmp))
        except ValueError:
            assert not Path("ledger").exists() and not mcp_calls.exists()
            assert bool(replies) == (server.target == target)
        else:
            raise AssertionError("Missing catalog attestation or forbidden call accepted")
    print("Catalog-only mode verified names and blocked both search and fragment reads")
    del os.environ["OPENCODE_CATALOG_ONLY"]
    server.catalog_only = False
    server.reject = True
    summarize = runpy.run_path(str(ROOT / "scripts/summarize-provider-error.py"))["summarize"]
    try:
        with tempfile.TemporaryDirectory() as tmp:
            driver["run"](config, "openrouter", MODELS[1], "Inspect " + target, Path(tmp))
    except driver["ProviderFailure"] as failure:
        event = {"type": "error", "error": failure.args[0]}
        metadata = summarize("opencode", json.dumps(event), "")
        assert metadata["status_codes"] == [400] and metadata["retryable"] is False, metadata
        assert metadata["failure_categories"] == ["invalid_schema"], metadata
        assert "PRIVATE_API_CANARY" not in json.dumps(metadata)
        print("HTTP 400 invalid_schema correctly rejected with redacted diagnostics")
    else:
        raise AssertionError("Provider rejection accepted")


if __name__ == "__main__":
    if sys.argv[1:2] == ["mcp"]:
        mcp()
        sys.exit(0)
    seen, replies = [], []
    safe = {key: os.environ[key] for key in ("PATH", "HOME")}
    os.environ.clear()
    os.environ.update(safe)
    signal.signal(signal.SIGALRM, timeout)
    # Expanded independent sessions reached this harness alarm during catalog setup
    # after all recovery assertions passed; production deadlines are unchanged.
    signal.alarm(180)
    with ThreadingHTTPServer(("127.0.0.1", 0), Fixture) as server, tempfile.TemporaryDirectory() as work:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        old = Path.cwd()
        try:
            os.chdir(work)
            os.environ["XDG_DATA_HOME"] = work
            os.environ["XDG_CONFIG_HOME"] = work
            os.environ["OPENCODE_DISABLE_MODELS_FETCH"] = "true"
            assert subprocess.check_output(["opencode", "--version"], text=True).strip() == "1.18.17"
            probe(server)
        finally:
            os.chdir(old)
            server.shutdown()
