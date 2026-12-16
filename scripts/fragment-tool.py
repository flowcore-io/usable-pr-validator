"""Minimal stdio MCP adapter for the existing ledger-backed UUID reader."""

import json
from pathlib import Path
import subprocess
import sys

TOOL = {"name": "fragment", "description": "Read one full Usable fragment in the configured workspace.",
        "inputSchema": {"type": "object", "properties": {"uuid": {"type": "string"}},
                        "required": ["uuid"], "additionalProperties": False}}


def respond(method, params):
    if method == "initialize":
        return {"protocolVersion": params["protocolVersion"], "capabilities": {"tools": {}},
                "serverInfo": {"name": "grounding", "version": "1"}}
    if method == "tools/list":
        return {"tools": [TOOL]}
    if method == "tools/call" and params.get("name") == TOOL["name"]:
        args = params.get("arguments", {})
        value = args.get("uuid") if set(args) == {"uuid"} else None
        read = subprocess.run([sys.executable, "-I", str(Path(__file__).with_name("read-usable-fragment.py")),
                               value if isinstance(value, str) else ""], stdout=subprocess.PIPE, text=True)
        return {"isError": bool(read.returncode), "content": [{"type": "text",
                "text": "Fragment read failed" if read.returncode else read.stdout}]}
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
