#!/usr/bin/env python3
"""Evaluate deterministic Usable fragment reads from the per-run ledger."""

import argparse
import json
import re
import sys

UUID_PATTERN = re.compile(
    r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-8][0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}"
)
ERROR_CODES = {"invalid_invocation", "validation_error", "local_io_error", "response_too_large",
               "invalid_content_length", "malformed_json", "redirect_refused", "protocol_error",
               "network_error", "retry_exhausted"}
INPUT_SHAPES = {"nonobject", "missing_uuid", "extra_fields", "nonstring_uuid", "invalid_uuid"}
DENIAL_REASONS = {"permission_denied", "oversized", "unknown_json", "non_json_or_unreadable"}


def discovery_diagnostics(path):
    if not path:
        return []
    try:
        with open(path, "rb") as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - 65536))
            lines = handle.read().decode("utf-8", errors="replace").splitlines()
    except OSError:
        return []
    safe = []
    for line in lines:
        prefix = "Grounding discovery diagnostics: "
        if not line.startswith(prefix):
            continue
        try:
            values = json.loads(line[len(prefix):])
        except (ValueError, RecursionError):
            continue
        if not isinstance(values, list):
            continue
        for value in values[:100]:
            if (isinstance(value, dict) and set(value) == {"origin", "source", "workspace_match"}
                    and value["origin"] in ("returned_fragment", "nested_reference", "metadata_id",
                                            "search_text", "required_grounding_text", "prompt_text", "read_text",
                                            "grounding_text", "diagnostic_limit", "unmatched")
                    and value["source"] in ("vector", "graph", "hybrid", "unknown")
                    and (value["workspace_match"] is None or type(value["workspace_match"]) is bool)):
                if value not in safe:
                    safe.append(value)
    return safe


def _required(path):
    try:
        with open(path, encoding="utf-8") as handle:
            values = [line.strip().lower() for line in handle if line.strip()]
    except FileNotFoundError:
        return []
    if any(not UUID_PATTERN.fullmatch(value) for value in values):
        raise ValueError("required fragment file contains a non-UUID")
    return list(dict.fromkeys(values))


def _records(path):
    try:
        with open(path, encoding="utf-8") as handle:
            lines = list(handle)
    except FileNotFoundError:
        return []
    records = []
    for line in lines:
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError("grounding ledger contains malformed JSON") from exc
        fragment_id = record.get("fragment_id") if isinstance(record, dict) else None
        status = record.get("status") if isinstance(record, dict) else None
        attempt_id = record.get("attempt_id") if isinstance(record, dict) else None
        if not isinstance(fragment_id, str) or status not in {"pending", "success", "failed"}:
            raise ValueError("grounding ledger contains an invalid record")
        valid_identity = UUID_PATTERN.fullmatch(fragment_id) or (status == "failed" and fragment_id == "invalid-input")
        if not valid_identity:
            raise ValueError("grounding ledger contains an invalid record")
        if attempt_id is not None and (not isinstance(attempt_id, str) or not UUID_PATTERN.fullmatch(attempt_id)):
            raise ValueError("grounding ledger contains an invalid attempt ID")
        if status == "pending" and attempt_id is None:
            raise ValueError("pending grounding record has no attempt ID")
        error = record.get("error")
        safe_error = error if isinstance(error, str) and (error in ERROR_CODES or re.fullmatch(r"http_[1-5][0-9]{2}", error)) else "unknown"
        reason = record.get("denial_reason")
        safe_reason = reason if isinstance(reason, str) and reason in DENIAL_REASONS else "unknown"
        shape = record.get("input_shape")
        safe_shape = shape if isinstance(shape, str) and shape in INPUT_SHAPES else "unknown"
        records.append({"fragment_id": fragment_id.lower(), "status": status, "attempt_id": attempt_id,
                        "error": safe_error, "denial_reason": safe_reason, "input_shape": safe_shape})
    return records


def evaluate(required_path, ledger_path):
    required = _required(required_path)
    records = _records(ledger_path)
    successful = {record["fragment_id"] for record in records if record["status"] == "success"}
    completed_attempts = {
        (record["attempt_id"], record["fragment_id"])
        for record in records
        if record["attempt_id"] is not None and record["status"] in {"success", "failed"}
    }
    unresolved = {
        record["fragment_id"]
        for record in records
        if record["status"] == "pending"
        and (record["attempt_id"], record["fragment_id"]) not in completed_attempts
    }
    failed = sorted(
        {record["fragment_id"] for record in records if record["status"] == "failed"} | unresolved
    )
    missing = sorted(set(required) - successful)
    if missing or failed:
        status = "incomplete"
    elif not required:
        status = "not-required"
    else:
        status = "complete"
    return {
        "status": status,
        "required_count": len(required),
        "successful_count": len(successful),
        "missing_required": missing,
        "failed_attempts": failed,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--required", required=True)
    parser.add_argument("--ledger", required=True)
    parser.add_argument("--diagnostics", action="store_true")
    parser.add_argument("--provider-stderr")
    args = parser.parse_args(argv)
    try:
        result = evaluate(args.required, args.ledger)
        if args.diagnostics:
            records = _records(args.ledger)
            result = {"status": result["status"], "missing_count": len(result["missing_required"]),
                      "failed_count": len(result["failed_attempts"]),
                      "invalid_input": "invalid-input" in result["failed_attempts"],
                      "error_codes": sorted({r["error"] for r in records if r["status"] == "failed"})}
            malformed = [r for r in records if r["fragment_id"] == "invalid-input" and r["status"] == "failed"]
            if malformed:
                result["input_shapes"] = sorted({r["input_shape"] for r in malformed})
            denied = [r for r in records if r["status"] == "failed" and r["error"] == "http_403"]
            if denied:
                result["denial_reasons"] = sorted({r["denial_reason"] for r in denied})
                result["discovery_matches"] = discovery_diagnostics(args.provider_stderr)
    except (OSError, ValueError) as exc:
        print(f"Invalid grounding ledger: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, separators=(",", ":")))
    return 0 if result["status"] != "incomplete" else 1


if __name__ == "__main__":
    sys.exit(main())
