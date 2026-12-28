#!/usr/bin/env python3
"""Emit content-free provider failure metadata from private CLI output."""

from __future__ import annotations

import argparse
import json
import os
import re
import stat
from typing import Any

ALLOWED_ERROR_NAMES = {
    "APIError",
    "ContextOverflowError",
    "MessageAbortedError",
    "MessageOutputLengthError",
    "ProviderAuthError",
    "ProviderInitError",
    "ProviderModelNotFoundError",
    "StructuredOutputError",
    "UnknownError",
}

ALLOWED_ERROR_CODES = {
    "structured_finding_report_mismatch",
    "structured_finding_diff_invalid", "structured_finding_count", "structured_finding_shape",
    "structured_finding_location", "structured_finding_uninspected", "structured_finding_trigger_unchanged",
    "structured_finding_cause_missing",
    "structured_message_field_missing",
    "structured_completion_invalid",
    "structured_review_incomplete",
    "structured_grounding_incomplete",
    "structured_user_identity",
    "structured_duplicate_message",
    "structured_turn_identity",
    "structured_part_identity",
    "structured_final_object",
    "structured_nonfinal_turn",
    "structured_tool_unapproved",
    "structured_path_unapproved",
    "structured_path_directory_error",
    "structured_path_directory_completed",
    "structured_path_file_error",
    "structured_path_file_completed",
    "structured_path_missing_error",
    "structured_path_missing_completed",
    "structured_event_set",
    "structured_evidence_invalid",
    "structured_tool_incomplete",
    "structured_read_error",
    "structured_discovery_error",
    "structured_report_error",
    "structured_other_error",
    "structured_competing_prose",
    "structured_read_or_final_missing",
    "structured_verdict_fields",
    "structured_verdict_status_missing",
    "structured_verdict_status_duplicate",
    "structured_verdict_critical_missing",
    "structured_verdict_critical_duplicate",
    "structured_verdict_fields_extra",
    "structured_permission_denied",
    "structured_local_failure",
    "authentication_error",
    "context_length_exceeded",
    "insufficient_quota",
    "invalid_api_key",
    "invalid_prompt",
    "model_not_found",
    "rate_limit_exceeded",
    "server_error",
    "server_is_overloaded",
    "unauthorized",
    "usage_not_included",
}

MAX_INPUT_BYTES = 16 * 1024 * 1024
MAX_MESSAGE_CHARS = 65536
# Labels only: never return matched text, arbitrary codes, paths or identifiers.
CATEGORY_PATTERNS = {
    "context_limit": r"context_length_exceeded|maximum context length|exceeds? (?:the )?context window",
    "auth": r"invalid[ _]api[ _]key|authentication_error|unauthorized",
    "quota": r"insufficient[ _](?:credits|quota)|quota exceeded",
    "rate_limit": r"rate[ _]limit",
    "model_unavailable": r"model_not_found|no endpoints found|model (?:is )?not (?:found|supported)",
    "unsupported_parameter": r"unsupported (?:parameter|value)|does not support (?:temperature|top_p)",
    "unsupported_api": r"UnsupportedApiError|unsupported API for",
    "invalid_schema": r"invalid (?:JSON )?schema",
    "invalid_function_name": r"invalid function name",
    "local_transport": r"fetch failed|ECONNREFUSED|ENOTFOUND|ECONNRESET",
    "local_io": r"\bENOENT\b|\bEACCES\b|\bEPERM\b",
    "response_validation": r"(?:AI_)?TypeValidationError|InvalidResponseDataError",
}


def _categories(error: dict[str, Any]) -> set[str]:
    categories: set[str] = set()

    def inspect(value: Any, depth: int = 0) -> None:
        if depth > 8:
            return
        if isinstance(value, dict):
            for key in ("message", "responseBody", "data", "error", "cause"):
                if key in value:
                    inspect(value[key], depth + 1)
        elif isinstance(value, str) and len(value) <= MAX_MESSAGE_CHARS:
            if value.lstrip().startswith("{"):
                try:
                    inspect(json.loads(value), depth + 1)
                    return
                except (ValueError, RecursionError):
                    pass
            for category, pattern in CATEGORY_PATTERNS.items():
                if re.search(pattern, value, re.IGNORECASE):
                    categories.add(category)

    inspect(error)
    return categories or {"unknown"}


def _read_private_input(path: str) -> str:
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > MAX_INPUT_BYTES:
            raise ValueError("unavailable")
        data = stream.read(MAX_INPUT_BYTES + 1)
    if len(data) > MAX_INPUT_BYTES:
        raise ValueError("unavailable")
    return data.decode("utf-8", errors="replace")


def _error_object(event: Any) -> dict[str, Any] | None:
    if not isinstance(event, dict) or event.get("type") != "error":
        return None
    error = event.get("error")
    return error if isinstance(error, dict) else None


def _direct_code(error: dict[str, Any], data: dict[str, Any]) -> str | None:
    for value in (error.get("code"), data.get("code")):
        if not isinstance(value, str):
            continue
        return value if value in ALLOWED_ERROR_CODES else "unrecognized"
    return None


def _verification_diagnostics(data: dict[str, Any], code: str | None) -> dict[str, Any]:
    """A second publication boundary: reject unknown fields, prose and unbounded values."""
    safe: dict[str, Any] = {}
    shape = data.get("verdictShape")
    counts = {"outcome_sections", "status_total", "critical_total", "status_outcome", "status_grounding", "status_other"}
    if (code in {"structured_verdict_status_missing", "structured_verdict_status_duplicate",
                 "structured_verdict_critical_missing", "structured_verdict_critical_duplicate"}
            and isinstance(shape, dict) and set(shape) == counts | {"truncated"}
            and all(type(shape[key]) is int and 0 <= shape[key] <= 1000 for key in counts)
            and type(shape["truncated"]) is bool):
        safe["verdict_shape"] = shape
    failure = data.get("toolFailure")
    tools = {"structured_discovery_error": {"grounding", "search"}, "structured_read_error": {"read"},
             "structured_report_error": {"report"}, "structured_other_error": {"other"}}
    if (code in tools and isinstance(failure, dict)
            and set(failure) == {"tool", "category", "argument_shape", "error_truncated"}
            and isinstance(failure["tool"], str) and failure["tool"] in tools[code]
            and isinstance(failure["category"], str) and failure["category"] in {
                "invalid_request", "permission", "not_found", "throttled", "timeout", "transport", "other"}
            and isinstance(failure["argument_shape"], str)
            and failure["argument_shape"] in {"not_applicable", "invalid", "workspace_id", "uuid"}
            and type(failure["error_truncated"]) is bool):
        safe["tool_failure"] = failure
    completion = data.get("completionFailure")
    if (code == "structured_review_incomplete" and isinstance(completion, dict)
            and set(completion) == {"reason", "attempts_used", "recovery_used"}
            and isinstance(completion["reason"], str) and completion["reason"] in {
                "inspection_pending", "missing_changed_inspection", "access_denied", "budget_exhausted", "grounding_unavailable"}
            and type(completion["attempts_used"]) is int and completion["attempts_used"] in {1, 2}
            and type(completion["recovery_used"]) is bool
            and completion["recovery_used"] == (completion["attempts_used"] == 2)):
        safe["completion_failure"] = completion
    final = data.get("finalEvidence")
    if (code == "structured_read_or_final_missing" and isinstance(final, dict)
            and set(final) == {"approved_changed_read", "tool_count", "structured_output_only", "exact_input_match"}
            and all(type(final[key]) is bool for key in ("approved_changed_read", "structured_output_only", "exact_input_match"))
            and isinstance(final["tool_count"], str) and final["tool_count"] in {"zero", "one", "multiple"}):
        safe["final_evidence"] = final
    failure = data.get("protocolFailure")
    if (code == "structured_message_field_missing" and isinstance(failure, dict)
            and (set(failure) == {"stage", "field"} or (
                set(failure) == {"stage", "field", "read_status", "input_shape"}
                and failure.get("stage") == "read_evidence" and failure.get("field") == "read_path"
                and isinstance(failure["read_status"], str) and failure["read_status"] in {"error", "completed"}
                and isinstance(failure["input_shape"], str)
                and failure["input_shape"] in {"empty", "nonobject", "missing_path", "invalid_path"}))
            and isinstance(failure["stage"], str) and failure["stage"] in {
                "user_header", "message_ids", "assistant_header", "part_header", "tool_state",
                "text_content", "final_report", "read_evidence", "unknown"}
            and isinstance(failure["field"], str) and failure["field"] in {
                "message_header", "message_identity", "role", "session_identity", "parent_identity",
                "provider_identity", "model_identity", "timing", "completion", "finish", "parts",
                "part_message_identity", "part_type", "tool_state", "tool_status", "tool_name",
                "text_content", "tool_input", "read_path", "read_output", "other"}):
        safe["protocol_failure"] = failure
    return safe


def summarize(provider: str, stdout_text: str, stderr_text: str) -> dict[str, Any]:
    names: set[str] = set()
    statuses: set[int] = set()
    codes: set[str] = set()
    retryable_values: list[bool] = []
    malformed_lines = 0
    error_events = 0
    categories: set[str] = set()
    local_phases: set[str] = set()
    local_kinds: set[str] = set()
    verification: list[dict[str, Any]] = []

    for line in stdout_text.splitlines():
        if not line.strip():
            continue
        try:
            event = json.loads(line)
        except (ValueError, TypeError, RecursionError):
            malformed_lines += 1
            continue

        error = _error_object(event)
        if error is None:
            continue
        error_events += 1
        categories.update(_categories(error))

        name = error.get("name")
        if isinstance(name, str):
            names.add(name if name in ALLOWED_ERROR_NAMES else "unrecognized")

        data = error.get("data")
        if not isinstance(data, dict):
            data = {}

        status = data.get("statusCode")
        if isinstance(status, int) and not isinstance(status, bool) and 100 <= status <= 599:
            statuses.add(status)

        retryable = data.get("isRetryable")
        if isinstance(retryable, bool):
            retryable_values.append(retryable)

        code = _direct_code(error, data)
        if code is not None:
            codes.add(code)
        if name == "StructuredOutputError" and len(verification) < 4:
            diagnostics = _verification_diagnostics(data, code)
            if diagnostics and diagnostics not in verification:
                verification.append(diagnostics)
        if code == "structured_local_failure":
            for field, allowed, values in (
                ("localPhase", {"input", "checkout", "snapshot", "configuration", "startup", "session",
                                "catalog", "stream", "submit", "verify", "cleanup"}, local_phases),
                ("localKind", {"key", "attribute", "type", "value", "json", "recursion", "http",
                               "transport", "timeout", "io", "subprocess", "other"}, local_kinds),
            ):
                value = data.get(field)
                if value is not None:
                    values.add(value if isinstance(value, str) and value in allowed else "unknown")

    if any(retryable_values):
        retryable: bool | None = True
    elif retryable_values:
        retryable = False
    else:
        retryable = None

    missing_fields = []
    if not names:
        missing_fields.append("name")
    if not codes:
        missing_fields.append("code")
    if not retryable_values:
        missing_fields.append("retryable")
    if not statuses:
        missing_fields.append("status_code")

    safe_provider = provider if provider in {"opencode", "gemini"} else "unknown"
    metadata = {
        "provider": safe_provider,
        "structured_error_events": error_events,
        "malformed_output_lines": malformed_lines,
        "error_names": sorted(names),
        "status_codes": sorted(statuses),
        "error_codes": sorted(codes),
        "retryable": retryable,
        "missing_fields": sorted(missing_fields),
        "stdout_present": bool(stdout_text),
        "stderr_present": bool(stderr_text),
        "failure_categories": sorted(categories),
    }
    if local_phases or local_kinds:
        metadata.update(local_failure_phases=sorted(local_phases), local_failure_kinds=sorted(local_kinds))
    if verification:
        metadata["verification_diagnostics"] = verification
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--stdout-file", required=True)
    parser.add_argument("--stderr-file", required=True)
    args = parser.parse_args(argv)

    try:
        stdout_text = _read_private_input(args.stdout_file)
        stderr_text = _read_private_input(args.stderr_file)
    except (OSError, ValueError):
        metadata = summarize(args.provider, "", "")
        metadata["failure_categories"] = ["input_unavailable"]
        print(json.dumps(metadata, sort_keys=True, separators=(",", ":")))
        return 0
    print(json.dumps(summarize(args.provider, stdout_text, stderr_text), sort_keys=True, separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
