"""Minimal stdio MCP adapter for the existing ledger-backed UUID reader."""

import json
import os
import runpy
from pathlib import Path
import subprocess
import sys

READER = runpy.run_path(str(Path(__file__).with_name("read-usable-fragment.py")))
UUID_PATTERN = READER["UUID_PATTERN"]
ARGUMENT_HELP = ("Expected exactly {uuid: FRAGMENT_UUID}: a 36-character fragment UUID with "
                 "version 1-8 and RFC variant. Use a verified fragment identity, not a workspace "
                 "UUID, title, URL, query or placeholder. Invalid calls block grounding.")
TOOL = {"name": "fragment", "description": "Read one full Usable fragment in the configured workspace. " + ARGUMENT_HELP,
        "inputSchema": {"type": "object", "properties": {"uuid": {
            "type": "string", "minLength": 36, "maxLength": 36,
            "pattern": "^" + UUID_PATTERN.pattern + "$", "description": ARGUMENT_HELP}},
                        "required": ["uuid"], "additionalProperties": False}}


def required_references():
    path = os.environ.get("USABLE_REQUIRED_FRAGMENTS_FILE")
    if not path:
        return {}
    checker = runpy.run_path(str(Path(__file__).with_name("check-grounding-ledger.py")))
    ids = checker["_required"](path)
    if not ids:
        return {}
    ledger = os.environ.get("USABLE_GROUNDING_LEDGER", "/tmp/usable-grounding-ledger.jsonl")
    if checker["evaluate"](path, ledger)["status"] != "complete":
        raise ValueError("Required references need verified prefetch")
    return {"required_%s" % (i + 1): value for i, value in enumerate(ids)}


REFERENCES = required_references()
if REFERENCES:
    TOOL["description"] += " For a prefetched required source use its Required reference instead of copying a UUID."
    TOOL["inputSchema"]["properties"]["reference"] = {
        "type": "string", "enum": list(REFERENCES),
        "description": "Exact Required reference from the action-owned prefetched source heading."}
    TOOL["inputSchema"]["required"] = []
    TOOL["inputSchema"]["oneOf"] = [{"required": ["uuid"]}, {"required": ["reference"]}]


def respond(method, params):
    if method == "initialize":
        return {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                "serverInfo": {"name": "grounding", "version": "1"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        args = params.get("arguments", {})
        selected = (isinstance(args, dict) and set(args) == {"reference"}
                    and isinstance(args["reference"], str) and args["reference"] in REFERENCES)
        if selected:
            args = {"uuid": REFERENCES[args["reference"]]}
        reason = ("nonobject" if not isinstance(args, dict) else
                  "missing_uuid" if "uuid" not in args else
                  "extra_fields" if set(args) != {"uuid"} else
                  "nonstring_uuid" if not isinstance(args["uuid"], str) else
                  "invalid_uuid" if not UUID_PATTERN.fullmatch(args["uuid"]) else None)
        # Every rejected shape still goes through the ledger-backed reader with
        # an invalid sentinel. No malformed call can escape the grounding gate.
        value = args["uuid"] if reason is None else ""
        reader_env = dict(os.environ)
        reader_env.pop("USABLE_FRAGMENT_INPUT_SHAPE", None)
        if reason:
            reader_env["USABLE_FRAGMENT_INPUT_SHAPE"] = reason
        read = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("read-usable-fragment.py")),
                               value if isinstance(value, str) else ""], stdout=subprocess.PIPE, text=True, env=reader_env)
        return {"isError": bool(read.returncode), "content": [{"type": "text",
                "text": ("Invalid fragment arguments (" + reason + "). " + ARGUMENT_HELP if reason else
                         "Fragment read failed; grounding remains incomplete.") if read.returncode else read.stdout}]}
    raise ValueError("unsupported method")


if __name__ == "__main__":
    for line in sys.stdin:
        request = json.loads(line)
        if "id" not in request:
            continue
        reply = {"jsonrpc": "2.0", "id": request["id"]}
        try:
            reply["result"] = respond(request["method"], request.get("params", {}))
        except (KeyError, TypeError, ValueError, OSError):
            reply["error"] = {"code": -32602, "message": "Invalid grounding request"}
        print(json.dumps(reply), flush=True)
