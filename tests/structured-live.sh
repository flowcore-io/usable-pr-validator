#!/usr/bin/env bash
# CI-only compatibility fixture. Run the action driver, never its publication steps.
set -euo pipefail
umask 077
case "${OPENCODE_MODEL:-}" in
  anthropic/claude-haiku-4.5|openai/gpt-5-mini) ;;
  *) exit 1 ;;
esac
test -n "${OPENROUTER_API_KEY:-}" && test -n "${USABLE_API_TOKEN:-}" || {
  echo 'Required integration credentials unavailable' >&2
  exit 1
}
test "$(opencode --version)" = 1.18.17
export ACTION_PATH="$PWD"
fixture=$(mktemp -d "${RUNNER_TEMP:?}/structured-review.XXXXXXXX")
trap 'rm -rf -- "$fixture"; rm -f /tmp/opencode.json /tmp/validation-prompt.txt' EXIT
mkdir "$fixture/repo"
cd "$fixture/repo"
git init -q
git config user.email fixture@example.invalid
git config user.name fixture
git commit -qm base --allow-empty
BASE_BRANCH=$(git rev-parse HEAD)
echo 'color=green' > sample.txt
git add sample.txt
git commit -qm head
HEAD_BRANCH=$(git rev-parse HEAD)
export BASE_BRANCH HEAD_BRANCH
for sha in "$BASE_BRANCH" "$HEAD_BRANCH"; do
  git update-ref "refs/remotes/origin/$sha" "$sha"
done

export PROVIDER=opencode OPENCODE_PROVIDER=openrouter OPENCODE_STRUCTURED_REPORT=true
export OPENCODE_CATALOG_ONLY=true MAX_RETRIES=0 VALIDATION_TIMEOUT_MINUTES=3
export FALLBACK_OPENCODE_MODEL='' FALLBACK_OPENCODE_PROVIDER=''
export WORKSPACE_ID=60c10ca2-4115-4c1a-b6d7-04ac39fd3938
export MCP_URL=https://usable.dev/api/mcp MCP_SECRET_NAME=USABLE_API_TOKEN
export PR_NUMBER=1 PR_AUTHOR=fixture PR_TITLE=fixture PR_URL=https://example.invalid/fixture
export PROMPT_FILE="$fixture/prompt" PROMPT_OUTPUT_DIR="$fixture"
export USABLE_GROUNDING_LEDGER="$fixture/ledger" USABLE_REQUIRED_GROUNDING_FILE="$fixture/grounding"
export USABLE_REQUIRED_FRAGMENTS_FILE="$fixture/required" GITHUB_OUTPUT="$fixture/outputs"
export REPORT_VISIBILITY=metadata-only VALIDATION_REPORT_PATH="$fixture/report"
cat > "$PROMPT_FILE" <<'PROMPT'
This is a synthetic protocol test. Use read on sample.txt. The only rule is
that color must equal green. A different value is a critical issue.
Do not invoke search, grounding or any other tool except read and StructuredOutput.
In the Markdown report include a Summary section with the observed color and
the exact names of both advertised Usable fragment search functions, including
their tool namespace. Determine the verdict from the file. No separate narration.
PROMPT

"$ACTION_PATH/scripts/setup-mcp.sh" >/dev/null
unset USABLE_API_TOKEN
if ! "$ACTION_PATH/scripts/validate.sh" > "$fixture/log" 2>&1; then
  echo 'Structured compatibility failed. Private review output suppressed.' >&2
  # Fixed labels only. Never print model prose, server responses or credentials.
  for label in invalid_schema invalid_function_name StructuredOutputError APIError ContextOverflowError; do
    if grep -Fq "\"$label\"" "$fixture/log"; then echo "Diagnostic: $label"; fi
  done
  exit 1
fi
for expected in validation_status=passed validation_passed=true critical_issues=0 grounding_status=not-required report_ready=true; do
  grep -Fxq "$expected" "$GITHUB_OUTPUT" || exit 1
done
echo 'Verified a changed-file read, both scoped search tool names and a structured PASS/0.'
