#!/usr/bin/env bash
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
FIXTURE=$(mktemp -d "${TMPDIR:-/tmp}/validator-mcp-config.XXXXXX")
cleanup() {
  rm -rf "$FIXTURE"
  rm -f /tmp/opencode.json /tmp/gemini-settings.json
}
trap cleanup EXIT

run_setup() {
  local provider="$1"
  (
    cd "$FIXTURE"
    USABLE_API_TOKEN="test-token-not-secret" \
      MCP_SECRET_NAME="USABLE_API_TOKEN" \
      MCP_SERVER_URL="https://usable.dev/api/mcp" \
      WORKSPACE_ID="f3c9feef-b8e6-4a23-bda0-0d90cd5162d1" \
      PROVIDER="$provider" \
      OPENCODE_PROVIDER="openrouter" \
      OPENCODE_MODEL="test/model" \
      "$ROOT/scripts/setup-mcp.sh" >/dev/null
  )
}

run_setup opencode
python3 -c 'import json; d=json.load(open("/tmp/opencode.json")); assert d["mcp"]["usable"]["enabled"] is True; assert d["tools"]["usable_get-memory-fragment-content"] is False; assert d["provider"]["openrouter"]["models"]["test/model"] == {"status":"active"}'

# Both targets survive deprecation, including two models on the same provider.
for fallback_provider in openrouter anthropic; do
  (
    cd "$FIXTURE"
    USABLE_API_TOKEN=test-token-not-secret PROVIDER=opencode \
      OPENCODE_PROVIDER=openrouter OPENCODE_MODEL=openai/gpt-5-mini \
      FALLBACK_OPENCODE_PROVIDER="$fallback_provider" FALLBACK_OPENCODE_MODEL=anthropic/claude-haiku-5.5 \
      "$ROOT/scripts/setup-mcp.sh" >/dev/null
  )
  FALLBACK_PROVIDER="$fallback_provider" python3 -c 'import json,os; d=json.load(open("/tmp/opencode.json")); assert d["provider"]["openrouter"]["models"]["openai/gpt-5-mini"] == {"status":"active"}; assert d["provider"][os.environ["FALLBACK_PROVIDER"]]["models"]["anthropic/claude-haiku-5.5"] == {"status":"active"}'
done

run_setup gemini
python3 -c 'import json; d=json.load(open("/tmp/gemini-settings.json")); s=d["mcpServers"]["usable"]; assert "agentic-search-fragments" not in s.get("excludeTools", []); assert s["excludeTools"] == ["get-memory-fragment-content"]; assert s["headers"]["x-workspace-id"] == "f3c9feef-b8e6-4a23-bda0-0d90cd5162d1"'

# Credentials with JSON metacharacters must stay intact, not break or inject keys.
tricky_token='tok"en\\with","x-injected":"1'
(
  cd "$FIXTURE"
  USABLE_API_TOKEN="$tricky_token" MCP_SECRET_NAME="USABLE_API_TOKEN" \
    MCP_SERVER_URL="https://usable.dev/api/mcp" WORKSPACE_ID="f3c9feef-b8e6-4a23-bda0-0d90cd5162d1" \
    PROVIDER=opencode OPENCODE_PROVIDER=openrouter OPENCODE_MODEL=test/model \
    FALLBACK_OPENCODE_PROVIDER=anthropic "$ROOT/scripts/setup-mcp.sh" >/dev/null
)
TRICKY_TOKEN="$tricky_token" python3 -c 'import json, os; d=json.load(open("/tmp/opencode.json")); h=d["mcp"]["usable"]["headers"]; assert h == {"Authorization": "Bearer " + os.environ["TRICKY_TOKEN"], "x-workspace-id": "f3c9feef-b8e6-4a23-bda0-0d90cd5162d1"}, h; assert set(d["provider"]) == {"openrouter", "anthropic"}'

echo "MCP fragment-content tool is disabled for OpenCode and Gemini while search remains available."
