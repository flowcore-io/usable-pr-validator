#!/usr/bin/env bash
set -euo pipefail
umask 077

echo "::group::Running PR Validation"

SCRIPT_DIR="${ACTION_PATH:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
GROUNDING_LEDGER="${USABLE_GROUNDING_LEDGER:-/tmp/usable-grounding-ledger.jsonl}"
REQUIRED_FRAGMENTS_FILE="${USABLE_REQUIRED_FRAGMENTS_FILE:-/tmp/usable-required-fragments.txt}"
REQUIRED_GROUNDING_FILE="${USABLE_REQUIRED_GROUNDING_FILE:-/tmp/usable-required-grounding.md}"
REPORT_PATH="${VALIDATION_REPORT_PATH:-/tmp/validation-report.md}"
REPORT_VISIBILITY="${REPORT_VISIBILITY-metadata-only}"
REPORT_READY=false
REPORT_ERROR_COUNT=""

# Each real invocation owns its private transcript directory. Nested validation
# tests may remove the historical /tmp paths while the outer CLI is running.
# Library-mode fixtures keep their existing explicit file contract.
PROVIDER_OUTPUT_PATH=/tmp/validation-full-output.md
PROVIDER_STDERR_PATH=/tmp/validation-provider-stderr.log
if [ "${VALIDATE_SH_LIBRARY_ONLY:-false}" != "true" ]; then
  PROVIDER_OUTPUT_DIR=$(mktemp -d "${RUNNER_TEMP:-/tmp}/usable-provider.XXXXXX")
  chmod 700 "$PROVIDER_OUTPUT_DIR"
  PROVIDER_OUTPUT_PATH="$PROVIDER_OUTPUT_DIR/stdout.jsonl"
  PROVIDER_STDERR_PATH="$PROVIDER_OUTPUT_DIR/stderr.log"
  trap 'rm -rf -- "$PROVIDER_OUTPUT_DIR"' EXIT
fi

publish_safe_error_report() {
  # Callers may describe failures internally, but no supplied prose is public.
  "$SCRIPT_DIR/scripts/publish-validation-report.py" --error \
    --output "$REPORT_PATH" --grounding-status "${grounding_status:-incomplete}" || return 1
  REPORT_READY=true
  REPORT_ERROR_COUNT=1
}

write_outputs() {
  local validation_status="$1"
  local validation_passed="$2"
  local critical_issues="$3"
  local grounding_status="$4"
  if [ "$validation_status" = "error" ] && [ -n "$REPORT_ERROR_COUNT" ]; then
    critical_issues="$REPORT_ERROR_COUNT"
  fi
  if [ -n "${GITHUB_OUTPUT:-}" ]; then
    {
      echo "validation_status=$validation_status"
      echo "validation_passed=$validation_passed"
      echo "critical_issues=$critical_issues"
      echo "grounding_status=$grounding_status"
      if [ "$REPORT_READY" = true ] && [ -f "$REPORT_PATH" ]; then
        echo "report_ready=true"
      else
        echo "report_ready=false"
      fi
    } >> "$GITHUB_OUTPUT"
  fi
}

grounding_result() {
  "$SCRIPT_DIR/scripts/check-grounding-ledger.py" \
    --required "$REQUIRED_FRAGMENTS_FILE" \
    --ledger "$GROUNDING_LEDGER"
}

json_field() {
  python3 -c 'import json,sys; value=json.loads(sys.argv[1]);
for key in sys.argv[2].split("."):
    value=value[key]
print(len(value) if isinstance(value, list) else value)' "$1" "$2"
}

provider_error_metadata() {
  local provider="$1"
  "$SCRIPT_DIR/scripts/summarize-provider-error.py" \
    --provider "$provider" \
    --stdout-file "$PROVIDER_OUTPUT_PATH" \
    --stderr-file "$PROVIDER_STDERR_PATH" 2>/dev/null || \
    printf '%s\n' '{"error_codes":[],"error_names":[],"malformed_output_lines":0,"missing_fields":["code","name","retryable","status_code"],"provider":"unknown","retryable":null,"status_codes":[],"stderr_present":false,"stdout_present":false,"structured_error_events":0}'
}

metadata_retryable() {
  python3 -c 'import json,sys; value=json.loads(sys.argv[1]).get("retryable"); print("true" if value is True else "false" if value is False else "unknown")' "$1"
}

metadata_verdict_shape_invalid() {
  python3 -c 'import json,sys; value=json.loads(sys.argv[1]);
allowed = {"structured_verdict_status_missing", "structured_verdict_status_duplicate",
           "structured_verdict_critical_missing", "structured_verdict_critical_duplicate",
           "structured_verdict_fields_extra"}
print("true" if value.get("error_names") == ["StructuredOutputError"] and
                value.get("error_codes") and set(value["error_codes"]) <= allowed and
                not value.get("status_codes") and not value.get("malformed_output_lines") else "false")' "$1"
}

metadata_model_unavailable() {
  # Only explicit structured model errors authorize failover. In particular,
  # UnknownError can hide auth/billing failures and is not enough evidence.
  python3 -c 'import json,sys; value=json.loads(sys.argv[1]);
print("true" if ("ProviderModelNotFoundError" in value.get("error_names", []) or
                 "model_not_found" in value.get("error_codes", [])) and
                all(code == 404 for code in value.get("status_codes", [])) and
                all(code == "model_not_found" for code in value.get("error_codes", [])) and
                "ProviderAuthError" not in value.get("error_names", []) else "false")' "$1"
}

metadata_context_exhausted() {
  python3 -c 'import json,sys; value=json.loads(sys.argv[1]);
print("true" if value.get("error_names") == ["ContextOverflowError"] and
                all(code in (400, 413) for code in value.get("status_codes", [])) and
                all(code == "context_length_exceeded" for code in value.get("error_codes", [])) else "false")' "$1"
}

ensure_validation_deadline() {
  if [ -z "${VALIDATION_DEADLINE_EPOCH:-}" ]; then
    local timeout_minutes="${VALIDATION_TIMEOUT_MINUTES:-15}"
    VALIDATION_DEADLINE_EPOCH=$(( $(date +%s) + timeout_minutes * 60 ))
    export VALIDATION_DEADLINE_EPOCH
  fi
}

validation_remaining_seconds() {
  ensure_validation_deadline
  local remaining=$(( VALIDATION_DEADLINE_EPOCH - $(date +%s) ))
  if [ "$remaining" -gt 0 ]; then
    printf '%s\n' "$remaining"
  else
    printf '0\n'
  fi
}

sleep_before_validation_retry() {
  local wait_time="$1"
  local remaining
  remaining=$(validation_remaining_seconds)
  if [ "$remaining" -le "$wait_time" ]; then
    echo "::error::Validation time limit exhausted before another retry could start"
    return 1
  fi
  sleep "$wait_time"
}

# Function to verify git refs are available and test diff
verify_git_refs() {
  local base="${BASE_BRANCH}"
  local head="${HEAD_BRANCH}"
  local has_error=false
  
  echo "::group::🔍 Verifying Git Diff Setup"
  echo "Base branch: $base"
  echo "Head branch: $head"
  echo ""
  
  # Try to resolve base ref
  echo "Checking base ref..."
  local base_resolved=false
  for ref_format in "origin/$base" "$base" "refs/heads/$base" "refs/remotes/origin/$base"; do
    if git rev-parse "$ref_format" >/dev/null 2>&1; then
      echo "✅ Base ref available: $ref_format"
      local base_commit
      base_commit=$(git rev-parse "$ref_format")
      echo "   Commit: $base_commit"
      base_resolved=true
      break
    fi
  done
  
  if [ "$base_resolved" = false ]; then
    echo "::error::❌ Base ref not found: $base"
    echo "Available remote branches:"
    git branch -r | head -10
    has_error=true
  fi
  
  # Try to resolve head ref
  echo ""
  echo "Checking head ref..."
  local head_resolved=false
  for ref_format in "origin/$head" "$head" "HEAD" "refs/heads/$head" "refs/remotes/origin/$head"; do
    if git rev-parse "$ref_format" >/dev/null 2>&1; then
      echo "✅ Head ref available: $ref_format"
      local head_commit
      head_commit=$(git rev-parse "$ref_format")
      echo "   Commit: $head_commit"
      head_resolved=true
      break
    fi
  done
  
  if [ "$head_resolved" = false ]; then
    echo "::error::❌ Head ref not found: $head"
    echo "Current HEAD:"
    git rev-parse HEAD || echo "HEAD not available"
    has_error=true
  fi
  
  # Test git diff commands
  echo ""
  echo "Testing git diff commands..."
  
  # Test three-dot diff (what AI will use)
  if git diff --name-only "origin/$base...origin/$head" >/dev/null 2>&1; then
    echo "✅ Three-dot diff works: origin/$base...origin/$head"
    local file_count
    file_count=$(git diff --name-only "origin/$base...origin/$head" | wc -l)
    echo "   Files changed: $file_count"
  elif git diff --name-only "origin/$base..$head" >/dev/null 2>&1; then
    echo "⚠️  Three-dot diff failed, but two-dot diff works"
    local file_count
    file_count=$(git diff --name-only "origin/$base..$head" | wc -l)
    echo "   Files changed: $file_count"
  elif git diff --name-only "$base...$head" >/dev/null 2>&1; then
    echo "⚠️  Standard diff works without origin/ prefix"
    local file_count
    file_count=$(git diff --name-only "$base...$head" | wc -l)
    echo "   Files changed: $file_count"
  else
    echo "::error::❌ Git diff command failed!"
    echo "Attempted formats:"
    echo "  - origin/$base...origin/$head"
    echo "  - origin/$base..$head"
    echo "  - $base...$head"
    has_error=true
  fi
  
  if [ "$has_error" = true ]; then
    echo ""
    echo "::error::❌ Git diff setup has errors. Validation may fail."
    echo "The AI will attempt to use fallback methods, but results may be incomplete."
    echo "::endgroup::"
    return 1
  else
    echo ""
    echo "✅ Git diff setup verified successfully"
    echo "::endgroup::"
    return 0
  fi
}

# Generate compact diff summary with file paths, change status, and line ranges.
#
# Each file is annotated with its change status (ADDED / MODIFIED / DELETED / RENAMED)
# so the validating LLM knows NOT to try reading deleted files. Previous versions
# emitted a flat file list which caused the LLM to repeatedly fail tool calls on
# deleted files and occasionally trip the doom-loop detector.
generate_diff_summary() {
  local base_ref="origin/${BASE_BRANCH}"
  local head_ref="origin/${HEAD_BRANCH}"

  # Verify refs exist before generating summary
  if ! git rev-parse "$base_ref" >/dev/null 2>&1; then
    echo "⚠️ **Unable to generate diff summary**: Base ref not found: $base_ref"
    return 1
  fi

  if ! git rev-parse "$head_ref" >/dev/null 2>&1; then
    echo "⚠️ **Unable to generate diff summary**: Head ref not found: $head_ref"
    return 1
  fi

  local file_count
  file_count=$(git diff --name-only "$base_ref...$head_ref" 2>/dev/null | wc -l | tr -d ' ')

  if [ "$file_count" -eq 0 ]; then
    echo "ℹ️ **No files changed** in this PR"
    return 0
  fi

  # Build a temp file mapping `filepath<TAB>STATUS` so the numstat loop below
  # can annotate each entry. We use a temp file instead of a bash associative
  # array for portability (bash 3 on macOS, the while-read subshell, etc).
  local status_file
  status_file=$(mktemp)
  # shellcheck disable=SC2064
  trap "rm -f '$status_file'" RETURN

  git diff --name-status "$base_ref...$head_ref" 2>/dev/null | \
    while IFS=$'\t' read -r status_code path_a path_b; do
      local status_label=""
      local display_path="$path_a"
      case "$status_code" in
        A)   status_label="ADDED" ;;
        M)   status_label="MODIFIED" ;;
        D)   status_label="DELETED" ;;
        T)   status_label="TYPE-CHANGED" ;;
        R*)  status_label="RENAMED from $path_a"; display_path="$path_b" ;;
        C*)  status_label="COPIED from $path_a"; display_path="$path_b" ;;
        *)   status_label="CHANGED" ;;
      esac
      printf '%s\t%s\n' "$display_path" "$status_label" >> "$status_file"
    done

  # Helper to look up a file's status; defaults to "CHANGED" if not found.
  lookup_status() {
    local needle="$1"
    local line
    line=$(grep -F -m 1 $'\t' <(awk -F'\t' -v p="$needle" '$1==p {print}' "$status_file"))
    if [ -n "$line" ]; then
      echo "$line" | cut -f2-
    else
      echo "CHANGED"
    fi
  }

  echo "## 📋 Changed Files Summary"
  echo ""
  echo "**Total files changed**: $file_count"
  echo ""
  echo "**Instructions for Validation:**"
  echo "1. Review the list below to understand what changed"
  echo "2. Each file is annotated with its **Status** (ADDED / MODIFIED / DELETED / RENAMED)"
  echo "3. **Read** files with Status ADDED, MODIFIED, RENAMED, or TYPE-CHANGED using: \`cat path/to/file.ts\`"
  echo "4. **DO NOT** try to read files with Status DELETED — they no longer exist in the working tree. If your read fails with 'File not found', stop retrying and trust the status annotation."
  echo "5. Check related files when needed (imports, configs, etc.)"
  echo "6. Focus validation on the modified line ranges shown"
  echo ""
  echo "---"
  echo ""

  # Get list of changed files with their change stats
  git diff --numstat "$base_ref...$head_ref" 2>/dev/null | while read -r additions deletions filepath; do
    # Skip if filepath is empty
    [ -z "$filepath" ] && continue

    # numstat uses "old => new" notation for renames; peel off the new path
    # so the status lookup matches what name-status emitted.
    case "$filepath" in
      *" => "*)
        filepath=$(printf '%s' "$filepath" | sed -E 's/.*=> *//' | tr -d '{}')
        ;;
    esac

    local file_status
    file_status=$(lookup_status "$filepath")

    echo "### \`$filepath\`"
    echo "- **Status**: $file_status"

    # Handle binary files (shown as "-" in numstat)
    if [ "$additions" = "-" ]; then
      echo "- **Type**: Binary file"
    else
      echo "- **Changes**: +${additions} lines, -${deletions} lines"

      if [ "$file_status" = "DELETED" ]; then
        echo "- **Note**: File was deleted — do NOT attempt to read it. Inspect the diff below (or \`git show HEAD^:$filepath\`) if you need to see its former contents."
      else
        # Get the line ranges that changed (unified diff format gives us @@ markers)
        # -U0 means no context, just the changed lines
        local line_ranges
        line_ranges=$(git diff -U0 "$base_ref...$head_ref" -- "$filepath" 2>/dev/null | \
          grep "^@@" | \
          sed 's/@@ -[0-9,]* +\([0-9,]*\) @@.*/Line \1/' | \
          head -10 | \
          tr '\n' ', ' | \
          sed 's/, $//')

        if [ -n "$line_ranges" ]; then
          echo "- **Modified ranges**: $line_ranges"
        fi
      fi
    fi
    echo ""
  done
}

# Prepare prompt with placeholder replacement
# 
# Uses bash native string replacement for simplicity and safety.
# For current scope (8 placeholders), this is efficient and readable.
# 
# Alternative approaches considered:
# - envsubst: Would require careful escaping of $ symbols in prompts
# - sed: More complex escaping, harder to maintain
# - External templating tool: Adds dependency, overkill for current needs
#
# Current approach handles:
# - Multi-line content safely
# - Special characters without escaping issues
# - Fast execution (no external process spawning per placeholder)
grounding_read_instruction() {
  if [ "${PROVIDER:-}" = opencode ] && [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ]; then
    printf '%s\n' 'For a prefetched required source call grounding_fragment with exactly {"reference":"required_N"}, copying its Required reference label. For an additionally discovered source use exactly {"uuid":"FRAGMENT_UUID"} with its verified fragment UUID. Do not invoke python, a shell, or pass a command, URL, title, query or workspace ID as uuid.'
  else
    printf '%s\n' "\`python3 ${SCRIPT_DIR}/scripts/read-usable-fragment.py FRAGMENT_UUID\`"
  fi
}

prepare_prompt() {
  local prompt_file="$1"
  local output_file="/tmp/validation-prompt.txt"
  
  # Generate compact diff summary
  echo "Generating diff summary..." >&2
  DIFF_SUMMARY=$(generate_diff_summary 2>&1)
  local summary_exit_code=$?
  
  if [ $summary_exit_code -ne 0 ]; then
    echo "::warning::Failed to generate diff summary. AI will need to discover changes manually." >&2
    DIFF_SUMMARY="⚠️ **Diff summary generation failed**

Please use git commands to discover changes:
\`\`\`bash
git diff --name-only origin/${BASE_BRANCH}...origin/${HEAD_BRANCH}
git diff origin/${BASE_BRANCH}...origin/${HEAD_BRANCH}
\`\`\`"
  else
    echo "✅ Diff summary generated successfully" >&2
    echo "   Files in summary: $(echo "$DIFF_SUMMARY" | grep -c "^###" || echo "0")" >&2
  fi
  
  # Create PR context block
  PR_CONTEXT="**PR #${PR_NUMBER}**: ${PR_TITLE}

**URL**: ${PR_URL}
**Author**: @${PR_AUTHOR}
**Labels**: ${PR_LABELS:-none}

**Description**:
${PR_DESCRIPTION:-No description provided}

---

${DIFF_SUMMARY}"

  # Add override comment if provided
  OVERRIDE_COMMENT="${OVERRIDE_COMMENT:-}"
  if [ -n "$OVERRIDE_COMMENT" ]; then
    PR_CONTEXT="${PR_CONTEXT}

**🔄 Override/Clarification Comment** (from @${COMMENT_AUTHOR:-unknown}):
\`\`\`
${OVERRIDE_COMMENT}
\`\`\`
"
  fi

  # Prepare web fetch policy based on flag
  local web_fetch_policy
  if [ "${ALLOW_WEB_FETCH:-false}" = "true" ]; then
    web_fetch_policy="**Web fetch is ENABLED** for this validation. You may use the \`web_fetch\` tool to retrieve external resources if needed for validation (e.g., checking external documentation, standards, or references). Use this capability responsibly and only when necessary."
  else
    web_fetch_policy="**Web fetch is DISABLED** for this validation. DO NOT use the \`web_fetch\` tool or attempt to download content from URLs. All validation must be performed using only the git repository contents, PR context, and Usable MCP knowledge base."
  fi

  # Read prompt template
  PROMPT_CONTENT=$(cat "$prompt_file")
  
  # Replace placeholders using bash string replacement (NOT sed)
  # This handles special characters safely
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{WEB_FETCH_POLICY\}\}/${web_fetch_policy}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_CONTEXT\}\}/${PR_CONTEXT}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{BASE_BRANCH\}\}/${BASE_BRANCH}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{HEAD_BRANCH\}\}/${HEAD_BRANCH}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_TITLE\}\}/${PR_TITLE}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_DESCRIPTION\}\}/${PR_DESCRIPTION:-No description provided}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_NUMBER\}\}/${PR_NUMBER}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_URL\}\}/${PR_URL}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_AUTHOR\}\}/${PR_AUTHOR}}"
  PROMPT_CONTENT="${PROMPT_CONTENT//\{\{PR_LABELS\}\}/${PR_LABELS:-none}}"

  if [ -f "$REQUIRED_GROUNDING_FILE" ]; then
    PROMPT_CONTENT="${PROMPT_CONTENT}

---

## Action-Owned Usable Grounding

The original MCP \`get-memory-fragment-content\` tool is disabled because affected model clients can generate invalid overloaded payloads. Keep using MCP search for discovery. Read any additionally discovered fragment only through this action-owned transport:

$(grounding_read_instruction)

Do not retry a failed deterministic read with alternate or placeholder arguments. Any helper failure makes grounding incomplete and the action will fail outside the model. The following required sources were prefetched and verified before model execution:

$(cat "$REQUIRED_GROUNDING_FILE")"
  fi
  
  # Caller prompts may contain old examples. Restate the machine contract last
  # without choosing a verdict or changing the assessment/grounding rules.
  PROMPT_CONTENT="${PROMPT_CONTENT}

---

## Final Verdict Contract (Action-Owned)

Before sending your final report, check its formatting yourself. End the report
with exactly one section named \`## Validation Outcome\`. Inside it, include
exactly one \`- **Status**:\` line whose value is either PASS or FAIL, and exactly
one \`- **Critical Issues**:\` line whose value is an integer from 0 to 1000.
PASS requires zero critical issues. If any critical finding remains, use FAIL
with the actual critical count; do not lower the count to match a PASS verdict.
Place the colon AFTER the closing bold markers. Use hyphen bullets, not a table.
Choose one actual status and one actual count; never copy placeholders, brackets,
the PASS/FAIL alternatives, or duplicate fields from a template. Preserve a FAIL
verdict when review or grounding is incomplete. Do not invent PASS or zero issues
to satisfy this format. Return the report in your final assistant answer."

  # Write to temp file
  touch "$output_file"
  chmod 600 "$output_file"
  printf '%s\n' "$PROMPT_CONTENT" > "$output_file"
  
  # Verify prompt is not empty
  if [ ! -s "$output_file" ]; then
    echo "::error::Prompt file is empty after placeholder replacement" >&2
    echo "  Original file size: $(wc -c < "$prompt_file") bytes" >&2
    echo "  This usually means:" >&2
    echo "  1. Prompt template file was empty" >&2
    echo "  2. GitHub environment variables not set" >&2
    echo "  3. Placeholder replacement failed" >&2
    return 1
  fi
  
  echo "$output_file"
}

# Run Gemini validation with retry logic
run_gemini() {
  local prompt_file="$1"
  local retry_count=0
  local max_retries="${MAX_RETRIES:-2}"

  ensure_validation_deadline

  while [ $retry_count -le "$max_retries" ]; do
    local remaining_seconds
    remaining_seconds=$(validation_remaining_seconds)
    if [ "$remaining_seconds" -le 0 ]; then
      echo "::error::Validation time limit exhausted"
      return 1
    fi
    echo "Attempt $((retry_count + 1))/$((max_retries + 1)): Running Gemini validation..."
    
    # Debug: Check prompt file
    if [ ! -f "$prompt_file" ]; then
      echo "::error::Prompt file does not exist: $prompt_file"
      return 1
    fi
    
    echo "Prompt file: $prompt_file"
    echo "Prompt file size: $(wc -c < "$prompt_file") bytes"
    echo "Prompt file lines: $(wc -l < "$prompt_file") lines"
    
    # Show detailed execution info
    echo "🤖 Running Gemini CLI"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "Model: $GEMINI_MODEL"
    echo "Prompt size: $(wc -c < "$prompt_file") bytes"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    
    # Run Gemini CLI and capture output
    set +e  # Temporarily disable exit on error to capture exit code

    # Feed the prompt via stdin, NOT as an argv argument. A large PR diff makes
    # the prompt exceed the kernel's per-argument cap (MAX_ARG_STRLEN, 128KB on
    # Linux) → "Argument list too long" (exit 126). gemini reads piped stdin as
    # the prompt when stdin is not a TTY (cli/src/gemini.tsx). `--prompt` is also
    # deprecated upstream. Keep the provider transcript private: fragment bodies
    # and other grounding content must not be copied into the public job log.
    : > "$PROVIDER_OUTPUT_PATH"
    : > "$PROVIDER_STDERR_PATH"
    chmod 600 "$PROVIDER_OUTPUT_PATH" "$PROVIDER_STDERR_PATH"
    # The shared deadline is hard: do not give a TERM-ignoring provider an
    # additional grace period beyond the remaining validation budget.
    timeout --signal=KILL "${remaining_seconds}s" \
      gemini -y -m "$GEMINI_MODEL" --output-format json \
      < "$prompt_file" > "$PROVIDER_OUTPUT_PATH" 2> "$PROVIDER_STDERR_PATH"
    local exit_code=$?
    
    set -e  # Re-enable exit on error
    
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    
    if [ $exit_code -eq 0 ]; then
      echo "✅ Gemini CLI completed successfully (exit code: 0)"
      echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
      return 0
    else
      echo "❌ Gemini CLI failed (exit code: $exit_code)"
      echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
      echo ""
      
      echo "⚠️ Attempt output is ephemeral; only allowlisted failure diagnostics are published"
      local failure_metadata
      failure_metadata=$(provider_error_metadata "gemini")
      echo "::notice::Provider failure metadata: $failure_metadata"
      
      # Prefer structured retryability metadata when available. Fall back to a
      # private content scan for older Gemini output that has no safe fields.
      local is_retryable=false
      local retryability
      retryability=$(metadata_retryable "$failure_metadata")
      if [ "$exit_code" -eq 124 ] || [ "$exit_code" -eq 137 ]; then
        is_retryable=true
      elif [ "$retryability" = "true" ]; then
        is_retryable=true
      elif [ "$retryability" = "unknown" ] && grep -q -i -E "(429|503|504|530|timeout|rate[- ]?limit|provider returned error|unmapped|ECONNRESET|EAI_AGAIN|socket hang up|deadline exceeded)" \
         "$PROVIDER_OUTPUT_PATH" "$PROVIDER_STDERR_PATH" 2>/dev/null; then
        is_retryable=true
      fi
      
      if [ "$is_retryable" = true ]; then
        retry_count=$((retry_count + 1))
        
        if [ $retry_count -le "$max_retries" ]; then
          wait_time=$((2 ** retry_count))
          echo "⏳ Rate limit or timeout detected. Retrying after ${wait_time} seconds..."
          sleep_before_validation_retry "$wait_time" || return 1
        else
          echo "::error::Maximum retries reached. Validation failed."
          return 1
        fi
      else
        # Non-retryable error
        echo "::error::Non-retryable provider error occurred."
        return 1
      fi
    fi
  done
  
  return 1
}

# Run OpenCode validation with retry logic.
# Args: $1 prompt file, $2 opencode-provider (optional, defaults to OPENCODE_PROVIDER),
#       $3 model id (optional, defaults to OPENCODE_MODEL).
# Returns: 0 success | 1 terminal failure | 2 retries exhausted
#          3 explicit model unavailability, context overflow or verdict-shape failure.
# Both 2 and 3 permit the caller's configured fallback within the shared deadline.
run_opencode() {
  local prompt_file="$1"
  local opencode_provider="${2:-${OPENCODE_PROVIDER:-openrouter}}"
  local model="${3:-${OPENCODE_MODEL:-moonshotai/kimi-k2.5}}"
  local retry_count=0
  local max_retries="${MAX_RETRIES:-2}"
  local full_model="${opencode_provider}/${model}"

  ensure_validation_deadline

  while [ $retry_count -le "$max_retries" ]; do
    local remaining_seconds
    remaining_seconds=$(validation_remaining_seconds)
    if [ "$remaining_seconds" -le 0 ]; then
      echo "::error::Validation time limit exhausted"
      return 2
    fi
    echo "Attempt $((retry_count + 1))/$((max_retries + 1)): Running OpenCode validation (${full_model})..."

    if [ ! -f "$prompt_file" ]; then
      echo "::error::Prompt file does not exist: $prompt_file"
      return 1
    fi

    echo "Prompt file: $prompt_file"
    echo "Prompt file size: $(wc -c < "$prompt_file") bytes"
    echo "Prompt file lines: $(wc -l < "$prompt_file") lines"

    echo "🤖 Running OpenCode CLI"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "Model: $full_model"
    echo "Prompt size: $(wc -c < "$prompt_file") bytes"
    echo "Remaining validation budget: ${remaining_seconds}s"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""

    set +e

    # A fresh invocation is used for every attempt because the non-interactive
    # CLI does not expose a safe continuation contract. The shared deadline
    # bounds primary retries and any later fallback invocation together.
    : > "$PROVIDER_OUTPUT_PATH"
    : > "$PROVIDER_STDERR_PATH"
    chmod 600 "$PROVIDER_OUTPUT_PATH" "$PROVIDER_STDERR_PATH"
    # The shared deadline is hard: do not give a TERM-ignoring provider an
    # additional grace period beyond the remaining validation budget.
    local -a command=(opencode run --format json -m "$full_model")
    if [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ]; then
      command=(python3 -I "$SCRIPT_DIR/scripts/opencode-structured.py"
        "$opencode_provider" "$model" "$PROVIDER_OUTPUT_DIR")
    fi
    timeout --signal=KILL "${remaining_seconds}s" "${command[@]}" \
      < "$prompt_file" > "$PROVIDER_OUTPUT_PATH" 2> "$PROVIDER_STDERR_PATH"
    local exit_code=$?

    set -e

    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"

    # An unresolved grounding attempt is permanent for this invocation.
    # Do not spend another attempt or switch models after ledger damage.
    if [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ] && ! grounding_result >/dev/null; then
      "$SCRIPT_DIR/scripts/check-grounding-ledger.py" --required "$REQUIRED_FRAGMENTS_FILE" \
        --ledger "$GROUNDING_LEDGER" --diagnostics --provider-stderr "$PROVIDER_STDERR_PATH" || true
      echo "::error::Grounding became incomplete during the structured review"
      return 1
    fi

    if [ $exit_code -eq 0 ]; then
      echo "✅ OpenCode CLI completed successfully (exit code: 0)"
      echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
      local probe_file
      probe_file=$(mktemp /tmp/validation-report.candidate.XXXXXX)
      chmod 600 "$probe_file"
      if extract_report "$PROVIDER_OUTPUT_PATH" opencode "$probe_file"; then
        rm -f "$probe_file"
        return 0
      fi
      rm -f "$probe_file"
      if [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ]; then
        echo "::error::The submitted structured verdict is invalid"
        return 1
      fi
      echo "::warning::Incomplete final assistant report detected; retrying the whole review within configured limits"
      retry_count=$((retry_count + 1))
      if [ $retry_count -le "$max_retries" ]; then
        local wait_time=$((2 ** retry_count))
        echo "⏳ Retrying incomplete final report after ${wait_time} seconds..."
        sleep_before_validation_retry "$wait_time" || return 2
      else
        echo "::error::Maximum retries reached. Validation failed (incomplete final report)."
        return 2
      fi
    else
      echo "❌ OpenCode CLI failed (exit code: $exit_code)"
      echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
      echo ""

      echo "⚠️ Attempt output is ephemeral; only allowlisted failure diagnostics are published"
      local failure_metadata
      failure_metadata=$(provider_error_metadata "opencode")
      echo "::notice::Provider failure metadata: $failure_metadata"

      if [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ] &&
         [ "$(metadata_verdict_shape_invalid "$failure_metadata")" = true ]; then
        # Discard the invalid report; only a fresh, fully verified review can recover.
        echo "::warning::Structured verdict fields are invalid; trying only the configured fallback review."
        return 3
      fi

      if [ "$(metadata_model_unavailable "$failure_metadata")" = "true" ]; then
        echo "::warning::Configured OpenCode model is unavailable; skipping retries of the same model."
        return 3
      fi

      local is_retryable=false
      local retryability
      retryability=$(metadata_retryable "$failure_metadata")
      if [ "$exit_code" -eq 124 ] || [ "$exit_code" -eq 137 ]; then
        is_retryable=true
      elif [ "$retryability" = "true" ]; then
        is_retryable=true
      elif [ "$retryability" = "unknown" ] && grep -q -i -E "(429|503|504|530|timeout|rate[- ]?limit|provider returned error|unmapped|ECONNRESET|EAI_AGAIN|socket hang up|deadline exceeded)" \
         "$PROVIDER_OUTPUT_PATH" "$PROVIDER_STDERR_PATH" 2>/dev/null; then
        is_retryable=true
      fi

      if [ "$is_retryable" = true ]; then
        if [ -n "${FALLBACK_OPENCODE_PROVIDER:-}" ] && [ -n "${FALLBACK_OPENCODE_MODEL:-}" ] &&
           [ "$full_model" != "${FALLBACK_OPENCODE_PROVIDER}/${FALLBACK_OPENCODE_MODEL}" ] &&
           [ "$(metadata_context_exhausted "$failure_metadata")" = "true" ]; then
          echo "::warning::Configured OpenCode model exceeded its context; skipping same-model retries."
          return 3
        fi
        retry_count=$((retry_count + 1))

        if [ $retry_count -le "$max_retries" ]; then
          local wait_time=$((2 ** retry_count))
          echo "⏳ Rate limit or timeout detected. Retrying after ${wait_time} seconds..."
          sleep_before_validation_retry "$wait_time" || return 2
        else
          echo "::error::Maximum retries reached. Validation failed (retryable)."
          return 2
        fi
      else
        echo "::error::Non-retryable provider error occurred."
        return 1
      fi
    fi
  done

  return 2
}

# Extract validation report from AI output
extract_report() {
  local full_output="$1"
  local provider="$2"
  local candidate_file="$3"
  
  if [ ! -f "$full_output" ]; then
    echo "::error::Full output file does not exist: $full_output"
    return 1
  fi

  if [ "$provider" = opencode ] && [ "${OPENCODE_STRUCTURED_REPORT:-false}" = true ]; then
    # Only the verified StructuredOutput field is written on successful exit.
    cat "$full_output" > "$candidate_file" || return 1
  elif ! "$SCRIPT_DIR/scripts/extract-provider-report.py" \
      --provider "$provider" "$full_output" > "$candidate_file"; then
    echo "::error::Could not isolate the final assistant response from provider output"
    return 1
  fi

  local normalized_file
  normalized_file=$(mktemp /tmp/validation-report.candidate.XXXXXX)
  chmod 600 "$normalized_file"
  if ! "$SCRIPT_DIR/scripts/parse-validation-report.py" --normalize "$candidate_file" > "$normalized_file"; then
    rm -f "$normalized_file"
    echo "::error::AI output did not contain a valid structured final verdict"
    return 1
  fi
  mv -f "$normalized_file" "$candidate_file"

  if ! "$SCRIPT_DIR/scripts/parse-validation-report.py" "$candidate_file" >/dev/null; then
    echo "::error::Normalized AI output did not contain a valid structured final verdict"
    return 1
  fi

  echo "✅ Structured report extracted"
  return 0
}

# Parse validation results and set GitHub outputs
parse_results() {
  local report_file="$1"
  local parsed validation_status validation_passed critical_issues
  parsed=$("$SCRIPT_DIR/scripts/parse-validation-report.py" "$report_file") || return 1
  validation_status=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["status"])' "$parsed")
  validation_passed=$(python3 -c 'import json,sys; print(str(json.loads(sys.argv[1])["passed"]).lower())' "$parsed")
  critical_issues=$(python3 -c 'import json,sys; print(json.loads(sys.argv[1])["critical_issues"])' "$parsed")
  echo "$validation_status|$validation_passed|$critical_issues"
}

# Main execution
main() {
  local grounding_json grounding_rc=0 grounding_status
  REPORT_READY=false
  REPORT_ERROR_COUNT=""
  rm -f "$REPORT_PATH" /tmp/validation-report.candidate.* /tmp/validation-report.safe.*
  if [[ "$REPORT_VISIBILITY" != "metadata-only" && "$REPORT_VISIBILITY" != "full" ]]; then
    echo "::error::Invalid report publication policy"
    write_outputs "error" "false" "0" "incomplete"
    return 1
  fi
  grounding_json=$(grounding_result) || grounding_rc=$?
  if [ "$grounding_rc" -eq 2 ]; then
    echo "::error::Grounding ledger is malformed"
    write_outputs "error" "false" "0" "incomplete"
    exit 1
  fi
  grounding_status=$(json_field "$grounding_json" status)
  if [ "${GROUNDING_PREFETCH_FAILED:-false}" = "true" ] || [ "$grounding_status" = "incomplete" ]; then
    grounding_status="incomplete"
    publish_safe_error_report
    write_outputs "error" "false" "1" "incomplete"
    echo "::error::Validation execution stopped because required grounding is incomplete"
    exit 1
  fi

  # Verify git refs before starting validation
  if ! verify_git_refs; then
    echo "::warning::Git diff verification failed. Continuing anyway, but validation may fail."
  fi
  
  # Determine which prompt file to use
  local actual_prompt_file=""
  
  # Check if fetch-prompt.sh created a merged/final prompt (takes precedence)
  local merged_prompt_file="${PROMPT_OUTPUT_DIR:-/tmp}/dynamic-prompt.md"
  if [ -f "$merged_prompt_file" ]; then
    echo "Using prompt prepared by fetch-prompt.sh (includes system prompt if configured)"
    actual_prompt_file="$merged_prompt_file"
  elif [ -n "$PROMPT_FILE" ] && [ -f "$PROMPT_FILE" ]; then
    echo "Using static prompt file: $PROMPT_FILE"
    actual_prompt_file="$PROMPT_FILE"
  else
    echo "::error::No valid prompt file found"
    echo "  - Merged prompt exists: $([ -f "$merged_prompt_file" ] && echo "yes" || echo "no")"
    echo "  - PROMPT_FILE: ${PROMPT_FILE:-not set}"
    echo "  - Custom prompt exists: $([ -n "$PROMPT_FILE" ] && [ -f "$PROMPT_FILE" ] && echo "yes" || echo "no")"
    exit 1
  fi
  
  # Prepare prompt with placeholder replacement
  echo "Preparing validation prompt..."
  prompt_with_replacements=$(prepare_prompt "$actual_prompt_file")
  
  echo "Prompt prepared: $prompt_with_replacements"

  # One shared deadline covers all primary attempts, backoff, and fallback.
  ensure_validation_deadline
  
  # Run validation with the configured provider.
  # Use `|| rc=$?` (not `set +e`) because run_opencode/run_gemini toggle errexit
  # internally to capture the CLI's exit code, which clobbers any outer set +e.
  local provider="${PROVIDER:-opencode}"
  local rc=0
  if [ "$provider" = "opencode" ]; then
    run_opencode "$prompt_with_replacements" "${OPENCODE_PROVIDER:-}" "${OPENCODE_MODEL:-}" || rc=$?

    # Fallback: exhausted retryable failures (rc=2), explicit missing model or
    # eligible context overflow/verdict shape (rc=3), only to the caller-configured model.
    # Terminal failures (rc=1) bypass fallback: switching cannot fix prompt/auth.
    if { [ "$rc" -eq 2 ] || [ "$rc" -eq 3 ]; } && [ -n "${FALLBACK_OPENCODE_PROVIDER:-}" ] && [ -n "${FALLBACK_OPENCODE_MODEL:-}" ]; then
      echo "::warning::Primary OpenCode model exhausted retries or cannot handle this request. Falling back to ${FALLBACK_OPENCODE_PROVIDER}/${FALLBACK_OPENCODE_MODEL}."
      rc=0
      run_opencode "$prompt_with_replacements" "${FALLBACK_OPENCODE_PROVIDER}" "${FALLBACK_OPENCODE_MODEL}" || rc=$?
    fi
  else
    run_gemini "$prompt_with_replacements" || rc=$?
  fi

  # A provider may have failed after starting an additional grounding read.
  grounding_rc=0
  grounding_json=$(grounding_result) || grounding_rc=$?
  if [ "$grounding_rc" -gt 1 ]; then
    echo "::error::Grounding ledger is malformed after validation"
    grounding_status="incomplete"
    publish_safe_error_report "The grounding ledger became invalid after provider execution."
    write_outputs "error" "false" "0" "incomplete"
    exit 1
  fi
  grounding_status=$(json_field "$grounding_json" status)
  if [ "$grounding_status" = "incomplete" ]; then
    # Reuse the content-free allowlist for CLI failures before cleanup erases the ledger.
    "$SCRIPT_DIR/scripts/check-grounding-ledger.py" --required "$REQUIRED_FRAGMENTS_FILE" \
      --ledger "$GROUNDING_LEDGER" --diagnostics --provider-stderr "$PROVIDER_STDERR_PATH" 2>/dev/null || true
  fi

  if [ "$rc" -ne 0 ]; then
    echo "::error::Validation execution failed"

    publish_safe_error_report "Validation execution failed before a valid final assistant report was available."
    write_outputs "error" "false" "0" "$grounding_status"
    echo "❌ Outputs set to error state"
    exit 1
  fi
  
  # Extract report from output
  echo "::group::Extracting validation report"
  echo "Provider output captured privately"
  if [ -f "$PROVIDER_OUTPUT_PATH" ]; then
    echo "✅ Full output file exists ($(wc -l < "$PROVIDER_OUTPUT_PATH") lines)"
  else
    echo "::error::Full output file does not exist!"
    publish_safe_error_report "The provider did not produce structured output for validation."
    write_outputs "error" "false" "1" "$grounding_status"
    exit 1
  fi

  local candidate_file
  candidate_file=$(mktemp /tmp/validation-report.candidate.XXXXXX)
  chmod 600 "$candidate_file"
  if ! extract_report "$PROVIDER_OUTPUT_PATH" "$provider" "$candidate_file"; then
    rm -f "$candidate_file"
    publish_safe_error_report "The provider completed, but its final assistant response was not a valid validation report."
    echo "::error::Failed to extract validation report"
    write_outputs "error" "false" "0" "$grounding_status"
    echo "::endgroup::"
    exit 1
  fi
  echo "::endgroup::"

  if ! "$SCRIPT_DIR/scripts/enforce-grounding-report.py" "$candidate_file" \
    --status "$grounding_status" \
    --required-count "$(json_field "$grounding_json" required_count)" \
    --missing-count "$(json_field "$grounding_json" missing_required)" \
    --failed-count "$(json_field "$grounding_json" failed_attempts)"; then
    rm -f "$candidate_file"
    publish_safe_error_report "The assistant report could not be safely combined with the action-owned grounding result."
    write_outputs "error" "false" "0" "$grounding_status"
    exit 1
  fi
  if ! "$SCRIPT_DIR/scripts/parse-validation-report.py" "$candidate_file" >/dev/null; then
    rm -f "$candidate_file"
    publish_safe_error_report "The grounded assistant report failed final validation and was not published."
    write_outputs "error" "false" "0" "$grounding_status"
    exit 1
  fi
  if ! "$SCRIPT_DIR/scripts/publish-validation-report.py" \
      --report "$candidate_file" --output "$REPORT_PATH" \
      --grounding-status "$grounding_status" --visibility "$REPORT_VISIBILITY"; then
    rm -f "$candidate_file"
    publish_safe_error_report
    write_outputs "error" "false" "0" "$grounding_status"
    return 1
  fi
  REPORT_READY=true
  # Encrypt only the strictly validated final candidate, never a provider transcript.
  # Opt-in failure remains a failed action; no plaintext diagnostic fallback.
  if [ -n "${ENCRYPTED_REPORT_RECIPIENT:-}" ] || [ -n "${ENCRYPTED_REPORT_RECIPIENT_SHA256:-}" ]; then
    if ! python3 "$SCRIPT_DIR/scripts/encrypt-validation-report.py" \
        --report "$candidate_file" --output "${REPORT_PATH}.cms"; then
      rm -f "$candidate_file" "${REPORT_PATH}.cms"
      write_outputs "error" "false" "1" "$grounding_status"
      return 1
    fi
    if [ -n "${GITHUB_OUTPUT:-}" ]; then
      echo "encrypted_report_ready=true" >> "$GITHUB_OUTPUT"
    fi
  fi
  rm -f "$candidate_file"
  
  # Parse results and set outputs
  echo "Parsing validation results..."
  
  # Set GitHub outputs and get results
  if [ -f "$REPORT_PATH" ]; then
    # parse_results writes to GITHUB_OUTPUT and returns display values
    results=$(parse_results "$REPORT_PATH")
    
    # Extract values for display (pipe-separated format)
    IFS='|' read -r validation_status validation_passed critical_issues <<< "$results"
    if [ "$grounding_status" = "incomplete" ]; then
      write_outputs "error" "false" "$critical_issues" "$grounding_status"
    else
      write_outputs "$validation_status" "$validation_passed" "$critical_issues" "$grounding_status"
    fi
    
    # Display summary
    echo ""
    echo "================================"
    echo "📊 Validation Results"
    echo "================================"
    # Never preview assistant prose, even for an explicit full-report caller.
    echo "Report visibility: $REPORT_VISIBILITY"
    echo ""
    echo "================================"
    echo "Status: $validation_status"
    echo "Critical Issues: $critical_issues"
    echo "Grounding Status: $grounding_status"
    echo "================================"
    if [ "$grounding_status" = "incomplete" ]; then
      echo "::error::Validation execution failed because a grounding read was unresolved"
      exit 1
    fi
  else
    echo "::error::Report file not generated"
    
    write_outputs "error" "false" "0" "$grounding_status"
    echo "❌ Outputs set to error state (no report)"
    exit 1
  fi
  
  echo "::endgroup::"
}

# Run main function unless sourced by the contract tests.
if [ "${VALIDATE_SH_LIBRARY_ONLY:-false}" != "true" ]; then
  main
fi
