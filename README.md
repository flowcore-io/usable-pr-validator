# 🤖 Usable PR Validator

> Validate Pull Requests against your Usable knowledge base standards using AI (OpenCode with OpenRouter, Anthropic, OpenAI, or Google Gemini)

[![GitHub Marketplace](https://img.shields.io/badge/Marketplace-Usable%20PR%20Validator-blue?logo=github)](https://github.com/marketplace/actions/usable-pr-validator)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Powered by Usable](https://img.shields.io/badge/Powered%20by-Usable-6366f1)](https://usable.dev)

## ✨ Features

- 🧠 **AI-Powered Validation**: Uses OpenCode with OpenRouter (default), Anthropic, OpenAI, or Google Gemini to understand context and architectural patterns
- 🔀 **Multi-Provider Support**: Choose between OpenRouter (75+ models), Anthropic, OpenAI, or Google Gemini
- 📚 **Usable Integration**: Validate PRs against your team's knowledge base stored in Usable
- 🔌 **MCP Protocol**: Connects directly to Usable's MCP server for real-time standards
- 🎯 **System Prompts**: Organization-wide validation standards fetched from Usable and auto-merged
- 🚀 **Dynamic Prompts**: Fetch latest validation prompts from Usable API (no static files needed!)
- 💬 **Comment-Triggered Revalidation**: Mention `@usable` in PR comments to trigger revalidation with context
- 📝 **Automatic Deviation Documentation**: AI creates knowledge base fragments when deviations are approved
- ⚙️ **Highly Configurable**: Customizable prompts, severity levels, and validation rules
- 🔄 **Reliable**: Automatic retry logic with exponential backoff for API failures
- 💬 **Smart PR Comments**: Updates existing comments to avoid spam
- 📊 **Controlled Reports**: Metadata-only artifacts and comments by default; detailed prose requires an explicit publication-approved opt-in
- 🔒 **Secure**: Proper secret handling with automatic cleanup

## 🚀 Quick Start (5 Minutes)

Self-hosted runners need `jq` on `PATH` to generate the MCP JSON configuration; it is preinstalled on GitHub-hosted runners.

### Prerequisites

**For OpenCode (default, supports OpenRouter, Anthropic, OpenAI):**
1. An API key for your chosen provider (e.g., [OpenRouter](https://openrouter.ai/settings/keys), [Anthropic](https://console.anthropic.com/), or [OpenAI](https://platform.openai.com/))
2. A Usable account with API token ([get one at usable.dev](https://usable.dev))
3. GitHub repository with pull requests

**For Google Gemini (alternative provider):**
1. A Google Cloud project with Vertex AI API enabled
2. A service account key with Vertex AI permissions
3. A Usable account with API token ([get one at usable.dev](https://usable.dev))
4. GitHub repository with pull requests

### Choosing a Provider

Provider selection works in two levels:

1. **`provider`** chooses the CLI tool: `opencode` (default) or `gemini`
2. **`opencode-provider`** chooses which AI service OpenCode connects to (only applies when `provider` is `opencode`)

```
provider
├── opencode (default)
│   └── opencode-provider
│       ├── openrouter (default) ─ 75+ models via OpenRouter
│       ├── anthropic             ─ Claude models direct
│       └── openai                ─ GPT models direct
└── gemini
    └── Uses Google Gemini directly (configured via gemini-model)
```

### Step 1: Create Validation Prompt

Create `.github/prompts/pr-validation.md` in your repository:

```markdown
# PR Validation Instructions

## CRITICAL OUTPUT INSTRUCTION
**START YOUR OUTPUT DIRECTLY WITH:** `# PR Validation Report`

## PR Context
{{PR_CONTEXT}}

## Your Task
Analyze the changes and validate against standards.

### Get PR Changes
```bash
git diff origin/{{BASE_BRANCH}}...{{HEAD_BRANCH}}
```

[See templates/ directory for complete examples]

### Step 2: Add GitHub Secrets

Go to your repository Settings → Secrets → Actions and add:

**For OpenCode (default):**
- `OPENCODE_API_KEY`: Your AI provider API key (e.g., [OpenRouter](https://openrouter.ai/settings/keys), [Anthropic](https://console.anthropic.com/), or [OpenAI](https://platform.openai.com/))
- `USABLE_API_TOKEN`: Your Usable API token (get from [usable.dev](https://usable.dev) → Settings → API Tokens)

> If using a non-default provider, also set `opencode-provider` and `opencode-model` in your workflow:
>
> | Provider | `opencode-provider` | `opencode-model` example |
> |----------|--------------------|-----------------------|
> | OpenRouter (default) | `openrouter` | `moonshotai/kimi-k2.5` |
> | Anthropic | `anthropic` | `claude-sonnet-4-5` |
> | OpenAI | `openai` | `gpt-4o` |

**For Gemini (alternative):**
- `GEMINI_SERVICE_ACCOUNT_KEY`: Base64-encoded service account JSON key

  ```bash
  cat service-account.json | base64
  ```

- `USABLE_API_TOKEN`: Your Usable API token (get from [usable.dev](https://usable.dev) → Settings → API Tokens)

### Step 3: Create Workflow

Create `.github/workflows/pr-validation.yml`:

```yaml
name: PR Validation

on:
  pull_request:
    branches: [main, develop]

permissions:
  contents: read
  pull-requests: write

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0

      - uses: flowcore-io/usable-pr-validator@v2.2.4
        with:
          prompt-file: '.github/prompts/pr-validation.md'
          workspace-id: 'your-workspace-uuid'
        env:
          OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
          USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

That's it! Your PRs will now be validated automatically. 🎉

## 📖 Configuration

### Inputs

| Input | Description | Required | Default |
|-------|-------------|----------|---------|
| `prompt-file` | Path to validation prompt markdown file (optional if `use-dynamic-prompts` is enabled) | | |
| `use-dynamic-prompts` | Fetch latest prompt from Usable API instead of using static file | | `false` |
| `prompt-fragment-id` | Usable fragment UUID to use as prompt (required when `use-dynamic-prompts` is `true`) | ✓ (with dynamic prompts) | |
| `workspace-id` | Usable workspace UUID (required - used to fetch MCP system prompt) | ✓ | |
| `required-fragment-ids` | Comma- or whitespace-separated fragment UUIDs to retrieve and verify before validation. Empty keeps legacy discovery behavior but reports grounding as `not-required`, not `complete`. | | |
| `merge-custom-prompt` | Merge fetched Usable prompt with custom `prompt-file` (only when both are provided) | | `true` |
| `provider` | AI provider to use (`opencode` or `gemini`) | | `opencode` |
| `opencode-structured-report` | Verify a dedicated OpenCode report tool and changed-file reads in an isolated session | | `false` |
| `opencode-provider` | AI provider for OpenCode (e.g., `openrouter`, `anthropic`, `openai`) | | `openrouter` |
| `opencode-model` | Model ID for OpenCode | | `moonshotai/kimi-k2.5` |
| `fallback-opencode-provider` | Optional provider to use after retryable failures, an explicit missing-model error or structured verdict-field errors; empty disables fallback | | |
| `fallback-opencode-model` | Fallback model ID; required when `fallback-opencode-provider` is set | | |
| `fallback-opencode-api-key-secret` | Fallback API key secret name; optional for the same provider because its key is reused, required for a different provider | | |
| `opencode-api-key-secret` | Secret name for the configured opencode-provider API key | | `OPENCODE_API_KEY` |
| `gemini-model` | Gemini model to use (when provider is `gemini`) | | `gemini-2.5-flash` |
| `service-account-key-secret` | Secret name for Gemini service account key | | `GEMINI_SERVICE_ACCOUNT_KEY` |
| `mcp-server-url` | Usable MCP server URL | | `https://usable.dev/api/mcp` |
| `mcp-token-secret` | Secret name for Usable API token | | `USABLE_API_TOKEN` |
| `fail-on-critical` | Fail build on critical violations | | `true` |
| `comment-mode` | PR comment behavior (`update`/`new`/`none`) | | `update` |
| `comment-title` | Title for PR comment (for multi-stage validation) | | `Automated Standards Validation` |
| `artifact-retention-days` | Days to retain reports | | `30` |
| `report-visibility` | `full` publishes the validated assistant report in comments/artifacts. `metadata-only` publishes only action-generated verdict/count/grounding; use it for confidential repositories or Usable context. | | `full` |
| `max-retries` | Maximum whole-review retry attempts for retryable provider failures or incomplete final reports (0-10) | | `2` |
| `timeout-minutes` | Hard shared time limit for provider attempts, backoff, and fallback (1-360 minutes) | | `15` |
| `base-ref` | Base reference for diff comparison. Useful for release-please branches to compare against last release tag instead of base branch. | | PR base branch |
| `head-ref` | Head reference for diff comparison | | PR head branch |
| `allow-web-fetch` | Allow AI to use web_fetch tool for external resources (security consideration) | | `false` |

> **Note**: You must set the `USABLE_API_TOKEN` secret and either `OPENCODE_API_KEY` (default provider) or `GEMINI_SERVICE_ACCOUNT_KEY` (gemini provider). Usable MCP integration is required for this action.

### Verified OpenCode reports (opt-in)

Set `opencode-structured-report: 'true'` with `provider: opencode`, `allow-web-fetch: 'false'` and full event commit SHAs for `base-ref` and `head-ref`. Check out the exact head with full history and keep tracked files clean. Leave the option off for deletion-only changes, reviews requiring shell or external access, and workflows using branch names.

Each attempt starts a password-protected loopback session with fresh state under the existing shared deadline. The action verifies HEAD, its tree and both remote refs. It supplies that identity to the model and limits tools to reading eligible tracked files, Usable search, the ledger-backed `grounding_fragment` UUID reader and `StructuredOutput`. At least one completed read of nonempty lines in a changed file must precede the single final report. This proves tool use. Reviewers must still inspect all relevant code and report insufficient evidence. Symlinks, untracked paths, environment files and filenames outside the safe path alphabet cannot satisfy inspection.

Separate narration is never part of the report. A competing verdict, incomplete session, tool error or inconsistent final call fails closed. The exact Markdown field goes through the existing parser, grounding ledger, publication controls and failure gates. A FAIL with no critical findings remains FAIL. No models or fallback settings change. Disable this input to restore the CLI transport.

Report-field failures use fixed diagnostic codes for a missing or duplicate Status/Critical Issues field, or extra Verdict/Outcome fields. These reports remain rejected. In structured mode, only these explicit field-shape errors may start one fresh review with the caller-configured fallback model, within the shared deadline. The rejected report is never repaired or published; an invalid fallback still fails the action. Other evidence, permission, grounding and verification errors remain terminal. No report text is exported in diagnostics.

A primary context overflow already eligible for retry skips further primary attempts when a distinct fallback is configured, within the shared deadline. Without one, existing retries apply. Failed grounding, terminal provider errors and local verification failures still stop validation.

When an additional fragment read receives HTTP 403, logs include only fixed denial categories and bounded structured-search provenance classifications, with workspace-match booleans. These describe returned metadata, not proof of the fragment's actual workspace or CI permissions. UUIDs, denial bodies, queries and fragment content remain private. Unrecognized result shapes never count as structured fragment results; every denied read still blocks validation.

The CLI validation path also logs the existing content-free grounding diagnostics before cleanup when additional reads remain unresolved: counts, allowlisted error categories, and supported denial classifications. Fragment IDs, queries, contents, and raw error text are excluded. An incomplete ledger still fails validation; diagnostics do not authorize retrying or accepting the verdict.

The diagnostic fallback distinguishes UUID presence in search text or prefetched grounding text from a structured result ID. These text labels do not establish fragment identity, workspace membership or permission to read it. Scans are bounded; an unmatched ID may be outside the scanned text.

A terminal tool turn without the required structured answer is incomplete output, including when a `StructuredOutput` tool input exists. It is never treated as a report. The existing bounded retry starts a fresh isolated review; it does not resume or accept partial evidence. Unresolved failed reads still block before this classification. Other missing protocol fields fail closed with the fixed `structured_message_field_missing` code, without exposing field names or transcript values. Explicit malformed answers, identity/tool/read mismatches and grounding failures remain blocking. This handles a reproducible verifier `KeyError`; redacted historical failure metadata alone does not prove which field was absent in a particular hosted run.

For an offline adapter check, run `python3 tests/structured_loopback.py` with OpenCode 1.18.17 on PATH. The probe uses a temporary Git fixture, synthetic catalog and loopback provider responses. It does not certify hosted provider compatibility.

For a bounded live check on an authorized same-repository PR, include `<!-- verify-structured-openrouter -->` in the PR body before opening or synchronizing it. Remove the marker after the check to avoid repeat calls. The two **Structured compatibility** jobs run the validation driver separately for Haiku 4.5 and GPT-5 mini on an isolated synthetic Git change. They require successful execution, one verified changed-file read, both scoped search function names in the private report, and PASS with zero critical issues. Each job has a three-minute validation budget and disables action retries and fallback. The configured workspace exposes tool schemas only. Any permission request stops the review. No report is posted or uploaded. The fixture tests transport compatibility. It does not assess the PR or verify access to fragment content. The three legacy integration jobs use the default CLI settings and tolerate action failures.

### 🧠 System Prompts (Automatic)

The action **automatically** includes system prompts to ensure high-quality validations. The final prompt is assembled in this order:

1. **Action System Prompt** (hardcoded in `system-prompt.md`)
   - Critical guidelines (no hallucination, verify file contents)
   - Output format requirements
   - Severity definitions
   - Usable MCP integration instructions

2. **Workspace MCP System Prompt** (fetched from Usable API)
   - Your workspace-specific Usable MCP guidelines
   - Fetched from `/api/workspaces/{workspace-id}/mcp-system-prompt`
   - Defines how to search and use your knowledge base

3. **User Prompt** (your validation rules)
   - Repository-specific validation criteria
   - Can be a static file or dynamic from Usable

This three-layer approach ensures:

- ✅ Consistent validation behavior across all repositories
- ✅ Proper Usable MCP integration
- ✅ Accurate, hallucination-free reports
- ✅ Flexibility for repo-specific rules

### 📋 Smart Diff Summary (Efficient Validation)

The action provides the AI with a **compact summary** of changed files rather than dumping massive diffs into the prompt. This makes validation more reliable, scalable, and cost-effective.

**What the AI Receives:**

```markdown
## 📋 Changed Files Summary

**Total files changed**: 15

### `src/app/api/users/route.ts`
- **Changes**: +45 lines, -12 lines
- **Modified ranges**: Line 10-25, Line 45-67, Line 89-102

### `src/lib/services/user.service.ts`
- **Changes**: +23 lines, -8 lines
- **Modified ranges**: Line 15-30, Line 55-61
```

**How the AI Uses It:**

1. **Reviews the summary** to understand scope and which files changed
2. **Reads specific files** on-demand using `cat` or `git show HEAD:path/to/file.ts`
3. **Focuses on modified line ranges** mentioned in the summary
4. **Checks dependencies** when needed (imports, configs, related files)
5. **Validates intelligently** without needing to process full diffs

**Benefits:**

- ✅ **Scalable**: Works with PRs of any size (even 100+ files)
- ✅ **Reliable**: AI doesn't need to run `git diff` (which can fail)
- ✅ **Efficient**: Reads only what it needs, not entire file contents upfront
- ✅ **Cost-effective**: Smaller prompt sizes = lower API costs
- ✅ **Intelligent**: Agentic approach lets the AI decide what to fetch

**Example Validation Flow:**

```text
Summary shows: src/app/api/subscription/route.ts changed (lines 10-25)

AI's approach:
1. cat src/app/api/subscription/route.ts          # Read the changed file
2. Focus on lines 10-25                            # That's what changed
3. cat src/lib/services/subscription.service.ts   # Check the imported service
4. grep "subscription-updated" flowcore.yml       # Verify event type exists
5. Report any violations found
```

This agent-driven approach is more robust than trying to inject massive git diffs into the prompt, especially for large PRs where diffs can exceed token limits.

### 🚀 Dynamic Prompts

Instead of maintaining static prompt files, you can now fetch prompts dynamically from your Usable workspace. This ensures you're always using the latest validation standards without manual updates.

**Benefits:**

- ✅ Always use the latest validation best practices
- ✅ Reduced setup complexity - no prompt file needed
- ✅ Automatic updates when your team's standards evolve
- ✅ Centralized prompt management in Usable

**How it works:**

1. Enable `use-dynamic-prompts: true`
2. Provide the `prompt-fragment-id` with your Usable fragment UUID
3. The action fetches that specific prompt from your Usable workspace
4. Automatically merges with system prompts (action + MCP)

**Examples:**

```yaml
# Dynamic user prompt from Usable
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    use-dynamic-prompts: true
    prompt-fragment-id: 'user-prompt-uuid'
    workspace-id: 'your-workspace-uuid'
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}

# Static user prompt file (most common)
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/prompts/pr-validation.md'
    workspace-id: 'your-workspace-uuid'
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

### Outputs

| Output | Description |
|--------|-------------|
| `validation-status` | Result: `passed` or `failed` |
| `validation-passed` | Boolean: `true` or `false` |
| `critical-issues` | Count of critical violations |
| `grounding-status` | Deterministic grounding result: `complete`, `incomplete`, or `not-required` |
| `report-artifact-name` | Name of report artifact |

## 🎯 Usage Examples

### Minimal Setup (OpenCode - default)

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/prompts/validate.md'
    workspace-id: 'your-workspace-uuid'
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

### With a fallback model on the same provider

This example pins the unreleased fix from PR #63. Replace `your-workspace-uuid`
with your workspace UUID. Both models use the same OpenRouter key, so no separate
fallback secret is needed. Use a reviewed release containing this fix once published.

```yaml
- uses: flowcore-io/usable-pr-validator@582af182655d136031f61f86c639d02d0a6e21a2
  with:
    prompt-file: '.github/prompts/validate.md'
    workspace-id: 'your-workspace-uuid'
    opencode-provider: 'openrouter'
    opencode-model: 'openai/gpt-5-mini'
    fallback-opencode-provider: 'openrouter'
    fallback-opencode-model: 'anthropic/claude-haiku-5.5'
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENROUTER_API_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

For a different fallback provider, also set `fallback-opencode-api-key-secret`
to its environment variable name and supply that variable in `env`.

### Using Gemini Instead

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/prompts/validate.md'
    workspace-id: 'your-workspace-uuid'
    provider: 'gemini'
  env:
    GEMINI_SERVICE_ACCOUNT_KEY: ${{ secrets.GEMINI_SERVICE_ACCOUNT_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

### With Custom MCP Server

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/prompts/validate.md'
    workspace-id: 'your-workspace-uuid'
    mcp-server-url: 'https://your-custom-mcp.com/api/mcp'
    mcp-token-secret: 'YOUR_CUSTOM_TOKEN'
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    YOUR_CUSTOM_TOKEN: ${{ secrets.YOUR_MCP_TOKEN }}
```

### Advanced Configuration

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/validation/standards.md'
    workspace-id: 'your-workspace-uuid'
    provider: 'opencode'
    opencode-provider: 'anthropic'
    opencode-model: 'claude-sonnet-4-5'
    mcp-server-url: 'https://confluence.company.com/api/mcp'
    mcp-token-secret: 'CONFLUENCE_TOKEN'
    fail-on-critical: true
    comment-mode: 'update'
    artifact-retention-days: 90
    max-retries: 3
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    CONFLUENCE_TOKEN: ${{ secrets.CONF_API_TOKEN }}
```

### Multiple Validation Stages

Use `comment-title` to create separate PR comments for each validation stage:

```yaml
jobs:
  validate-backend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      
      - uses: flowcore-io/usable-pr-validator@v2.2.4
        with:
          prompt-file: '.github/prompts/backend-standards.md'
          workspace-id: 'your-workspace-uuid'
          comment-title: 'Backend Validation'  # Creates unique comment
        env:
          OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
          USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}

  validate-frontend:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      
      - uses: flowcore-io/usable-pr-validator@v2.2.4
        with:
          prompt-file: '.github/prompts/frontend-standards.md'
          workspace-id: 'your-workspace-uuid'
          comment-title: 'Frontend Validation'  # Creates unique comment
        env:
          OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
          USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

> **Note**: Each `comment-title` creates a separate PR comment that updates independently. Artifacts are also uniquely named based on the title.

### Release-Please Integration

Validate all changes since the last release for release-please PRs:

```yaml
name: PR Validation

on:
  pull_request:
    branches: [main]

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
        with:
          fetch-depth: 0
      
      # Determine base reference for release-please branches
      - name: Get base reference
        id: base-ref
        run: |
          if [[ "${{ github.head_ref }}" == release-please--* ]]; then
            # For release-please branches, compare against last release tag
            LAST_TAG=$(git describe --tags --abbrev=0 2>/dev/null || echo "${{ github.event.pull_request.base.ref }}")
            echo "ref=${LAST_TAG}" >> $GITHUB_OUTPUT
            echo "Comparing against last release: ${LAST_TAG}"
          else
            # For regular PRs, use base branch
            echo "ref=${{ github.event.pull_request.base.ref }}" >> $GITHUB_OUTPUT
            echo "Comparing against base branch: ${{ github.event.pull_request.base.ref }}"
          fi
      
      - uses: flowcore-io/usable-pr-validator@v2.2.4
        with:
          prompt-file: '.github/prompts/pr-validation.md'
          workspace-id: 'your-workspace-uuid'
          base-ref: ${{ steps.base-ref.outputs.ref }}  # Custom base reference
        env:
          OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
          USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

> **Tip**: This ensures release-please PRs validate all accumulated changes since the previous release, not just the most recent commit.

## 📝 Prompt Engineering

### Best Practices

1. **Clear Output Format**: Always specify exact markdown structure
2. **Suppress Preamble**: Explicitly instruct to start with report header
3. **Context Limits**: Remind AI not to output fetched content or logs
4. **Severity Levels**: Define clear criteria for Critical/Important/Suggestion
5. **Examples**: Include good/bad patterns in prompt

### Placeholder Variables

Available in your prompt file:

- `{{PR_CONTEXT}}` - Full PR context (number, title, description, URL)
- `{{BASE_BRANCH}}` - Target branch (e.g., `main`)
- `{{HEAD_BRANCH}}` - Source branch (e.g., `feature/new-thing`)
- `{{PR_TITLE}}` - Just the PR title
- `{{PR_DESCRIPTION}}` - Just the PR description
- `{{PR_NUMBER}}` - Just the PR number
- `{{PR_URL}}` - Direct link to PR
- `{{PR_AUTHOR}}` - GitHub username
- `{{PR_LABELS}}` - Comma-separated labels

### Report Structure

Your prompt should instruct the AI to output this structure:

```markdown
# PR Validation Report

## Summary
[Brief overview of findings]

## Critical Violations ❌
[Must-fix issues - build fails if present]

## Important Issues ⚠️
[Should-fix issues - build passes but flagged]

## Suggestions ℹ️
[Nice-to-have improvements]

## Validation Outcome
- **Status**: PASS ✅ | FAIL ❌
- **Critical Issues**: [count]
- **Important Issues**: [count]
- **Suggestions**: [count]
```

The action isolates only the provider's completed final assistant response before parsing it. For OpenCode 1.18.17, it selects the terminal `step_start`/`step_finish` span by `messageID` and joins only completed text parts from that span; earlier assistant text, tool output, errors, and incomplete terminal events cannot become the report. Gemini CLI 0.7.0 uses only its top-level JSON `response` string. A single conservative preamble (for example, `Here is the requested PR validation report:`) and a full outer Markdown fence are normalized away, but multiple report headers remain invalid. Provider transcripts stay runner-local; logs contain only metadata counts and error codes.

### Publication boundary

**The default public report is the full validated report** (`report-visibility: full`), as before v2.2.9. v2.2.9 briefly changed the default to `metadata-only`. The rollback preserves the default for consumers on v2.2.8 or earlier. **If you pinned v2.2.9 and rely on its metadata-only default, set `report-visibility: metadata-only` explicitly before upgrading; otherwise detailed assistant reports will resume in comments and artifacts.** Parsing a valid final answer does not certify its prose as non-confidential, so confidential repositories should opt in to `report-visibility: metadata-only`. It constructs a new report from fixed action-owned text, the PASS/FAIL verdict, a bounded critical-issue count (0–1000), and the independently enforced grounding status. It never copies assistant summaries, findings, source excerpts, links, filenames, or retrieved standards into the report. Unknown visibility values, invalid UTF-8, oversized reports, invalid counts, and inconsistent grounding fail closed. The input report limit is 1 MiB.

Comments, artifacts, and action outputs use this publication boundary; the log never previews assistant prose. Comments also independently ignore supplied report text in metadata mode. `comment-mode: none` disables only comments, **not** artifacts. Each composite invocation has a unique report path and an explicit ready flag, so a setup failure cannot publish a previous invocation's report. Artifacts upload before comments; comments retain the action verdict and artifact link within a 60,000-byte UTF-8 limit.

`report-visibility: full` publishes validated assistant Markdown in comments and artifacts. It is not redaction or a confidentiality guarantee: a prompt-injected pull request can steer what the assistant writes. Use `metadata-only` for confidential customer repositories or confidential Usable context. In both modes, provider transcripts, prompts, config files, and assistant prose are not previewed in logs, and API publication failures never print exception/request bodies.

Action-owned private prompts/configuration and raw transcripts are owner-readable and cleaned up after the run. Use ephemeral runners and least-privilege Usable access: publication filtering does not prevent a provider from seeing authorized inputs, sandbox malicious code, remove provider-owned caches, certify model findings, or retroactively remove old comments/artifacts/logs. Verdicts and issue counts remain model-derived operational metadata, not deterministic proof of compliance. Required grounding and deterministic CI gates remain authoritative.

## 🔌 Usable Integration (Required)

### What is Usable?

Usable is a team knowledge base and memory system that stores your:

- Coding standards and conventions
- Architecture patterns and decisions
- Security requirements and best practices
- Project-specific documentation

**This action requires Usable** and connects to your Usable workspace via MCP (Model Context Protocol) to validate PRs against your living documentation. The integration is always enabled and provides the AI with access to your team's knowledge base.

### Setup

1. **Get Your Usable API Token**
   - Go to [usable.dev](https://usable.dev)
   - Navigate to Settings → API Tokens
   - Create a new token with `fragments.read` permission

2. **Add GitHub Secrets**

   ```bash
   # In your repo: Settings → Secrets → Actions
   USABLE_API_TOKEN=your_usable_token_here
   OPENCODE_API_KEY=your_api_key_here
   ```

3. **Configure Workflow**

  ```yaml
  - uses: flowcore-io/usable-pr-validator@v2.2.4
    with:
      prompt-file: '.github/prompts/pr-validation.md'
      workspace-id: 'your-workspace-uuid'
    env:
      OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
      USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
  ```

   > **Note**: Usable MCP integration is always enabled and uses `https://usable.dev/api/mcp` by default. You can customize the server URL with the `mcp-server-url` input if needed.

1. **Update Prompt to Use Usable**

   ```markdown
   ### Fetch Standards from Usable
   
   Use agentic-search-fragments to find relevant standards:
   - Coding standards for {{BASE_BRANCH}}
   - Architecture patterns
   - Security requirements
   - repo:your-repo-name tag
   
   Use MCP search for discovery. Read full details with the action-owned UUID-only helper described in the injected Action-Owned Usable Grounding section.
   ```

## 💬 Comment-Triggered Revalidation

**⚡ 2-Minute Setup** - Add comment-triggered validation to any repository!

### @usable Mentions

Trigger revalidations and approve deviations by commenting on a PR with `@usable`:

```text
@usable This PR intentionally uses console.log in debug utilities.
These files are specifically for debugging and need console output.
```

**What Happens**:

1. ✅ The action automatically triggers a revalidation
2. 📝 Your comment is passed to the AI validator
3. 🧠 The AI can:
   - **Understand the context** you've provided
   - **Approve deviations** from standards
   - **Document the decision** by creating a fragment in Usable
   - **Link the fragment** in the validation report
4. 📊 A new validation report is posted with the override applied

### Setting Up Comment Revalidation

Create `.github/workflows/comment-revalidation.yml`:

```yaml
name: Comment Revalidation

on:
  issue_comment:
    types: [created]

jobs:
  revalidate:
    # Only run for trusted commenters on a PR who mention @usable
    if: |
      github.event.issue.pull_request &&
      contains(github.event.comment.body, '@usable') &&
      contains(fromJSON('["OWNER", "MEMBER", "COLLABORATOR"]'), github.event.comment.author_association)
    
    # Use the reusable workflow - it handles everything!
    uses: flowcore-io/usable-pr-validator/.github/workflows/comment-revalidation.yml@v2.2.4
    with:
      workspace-id: 'your-workspace-uuid'  # REQUIRED
      prompt-file: '.github/prompts/pr-validation.md'  # Optional
      # Customize as needed:
      # use-dynamic-prompts: true
      # prompt-fragment-id: 'fragment-uuid'
      # provider: 'opencode'
      # opencode-model: 'moonshotai/kimi-k2.5'
      # comment-title: '🔄 Custom Title'
      # fail-on-critical: false
    secrets:
      OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
      USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
    permissions:
      contents: read
      pull-requests: write
```

**That's it!** Just 15 lines and you're done. The reusable workflow handles:

- ✅ Extracting PR details
- ✅ Checking out the correct commit
- ✅ Determining base ref (branch vs tag)
- ✅ Running validation with override context
- ✅ Posting results as a comment
- ✅ Adding reaction emoji to acknowledge

> **Security**: Comment revalidation runs with your secrets, so only comments from `OWNER`, `MEMBER`, or `COLLABORATOR` authors start it, and pull requests from forks are refused. The validator runs from a pinned release, never from the pull request checkout. Keep the `author_association` condition in your caller workflow too: reusable workflow versions before this fix do not enforce it. Organization members whose membership is private can show up as `CONTRIBUTOR`. Make the membership public, or add them as collaborators.

> **Access behavior**: `COLLABORATOR` includes read-only and triage collaborators; this gate does not require write permission. A trusted comment on a fork PR fails explicitly before checkout rather than silently skipping.

> **Release pin maintenance**: After publishing a stable release, update the full SHA and version comment in `.github/workflows/comment-revalidation.yml` to that release commit. `Revalidation Release Pin` checks both against GitHub's latest published stable release on publication, daily, and when its policy files change. v2.2.9 predates the comment publication and PR-context fixes in this PR; comment revalidation needs a release containing them before it works end to end. Update caller/template reusable-workflow refs to that release too. Shared `latest` promotion remains a separate protected operation.

> **Tip**: Copy `templates/comment-revalidation-workflow.yml` for a ready-to-use template

### How It Works

#### Example: Approving a Deviation

1. **PR has a violation**: Validator flags `console.log` usage

2. **Developer comments**:

   ```text
   @usable This is intentional. The debug utility needs console output 
   for troubleshooting production issues. Only used in /debug/ directory.
   ```

3. **Validator understands and documents**:
   - Creates a fragment in Usable titled "Approved Deviation: console.log in debug utilities"
   - Includes justification, conditions, PR link, and approver
   - Tags it as `deviation`, `approved`, `repo:your-repo`

4. **Report shows**:

   ```markdown
   ## Override Applied
   
   A deviation from standards has been approved and documented:
   
   - **Deviation**: console.log usage in debug utilities
   - **Justification**: Required for production troubleshooting
   - **Documentation**: Fragment created - "Approved Deviation: console.log in debug utilities" (ID: abc-123)
   - **Approved by**: @developer
   
   This deviation has been recorded in the knowledge base for future reference.
   ```

**Use Cases**:

- ✅ **Approve Deviations**: "This violation is acceptable because..."
- 🎯 **Focus Validation**: "@usable Focus on security issues only"
- 💡 **Provide Context**: "@usable This API change was approved by the architecture team"
- 🔄 **Re-run After Fixes**: "@usable Please revalidate now that I've fixed the issues"

**Benefits**:

- 📚 **Knowledge Base Grows**: Approved deviations are automatically documented
- 🔗 **Traceability**: Every deviation links back to the approving PR and person
- 🤝 **Team Communication**: Decisions are visible to everyone
- 🚀 **No Manual Work**: AI handles documentation automatically

## 🔒 Security

### Secret Handling

- Service account keys are base64-decoded to `/tmp` with `600` permissions
- Temporary files automatically cleaned up in `always()` block
- Never logged or exposed in outputs
- Use GitHub encrypted secrets for storage

### Permissions Required

```yaml
permissions:
  contents: read        # Read repository code
  pull-requests: write  # Post comments
```

### Security Best Practices

1. Rotate API keys regularly (OpenRouter or Google Cloud)
2. Use least-privilege service accounts (Gemini provider)
3. Review validation prompts for sensitive data
4. **Keep `allow-web-fetch` disabled** (default) unless you specifically need it
5. Use GitHub encrypted secrets for all API keys

### Web Fetch Security

The `allow-web-fetch` input controls whether the AI can download external resources during validation.

**Default: `false` (DISABLED)** - Recommended for most use cases

- ✅ **When to keep it disabled (default)**:
  - Standard PR validation using only your codebase and Usable knowledge base
  - Security-sensitive environments
  - When you want to ensure validation is fully reproducible
  - When you don't need external documentation or references

- ⚠️ **When you might enable it**:
  - Validating against external API documentation
  - Checking compliance with published standards (e.g., OWASP, RFC specs)
  - Verifying links in documentation PRs
  - Fetching external schema definitions

**Security implications when enabled**:

- AI can make HTTP requests to arbitrary URLs
- Could potentially expose internal URLs if mentioned in PR
- May introduce non-deterministic validation results
- Consider network egress policies and firewall rules

**Example of enabling**:

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    prompt-file: '.github/prompts/validate-api-docs.md'
    allow-web-fetch: true  # Only enable when needed
  env:
    OPENCODE_API_KEY: ${{ secrets.OPENCODE_API_KEY }}
    USABLE_API_TOKEN: ${{ secrets.USABLE_API_TOKEN }}
```

## 🐛 Troubleshooting

### OpenCode installation is reproducible

The action installs a pinned OpenCode CLI release through npm and verifies the
reported version before validation starts. This avoids depending on an
unverified remote installer archive and prevents transient CDN responses from
being passed to `tar`. Consumers do not need to install OpenCode themselves.

The CLI still reads a live model catalog. The action explicitly registers the
caller-selected primary and fallback models with `status: active`, preserving
catalog transport and capability metadata. A catalog deprecation label therefore
cannot silently disable a model the caller selected. This does not restore a
retired provider endpoint: the provider must still accept the model request.

An explicit structured `ProviderModelNotFoundError` or `model_not_found` error
with no HTTP status or only HTTP 404 skips same-model retries and tries the
configured fallback within the existing shared deadline. Auth, billing, malformed
requests, and opaque `UnknownError` failures remain blocking. No model is selected
automatically, and every successful fallback still needs a valid grounded report.

This behavior is verified with the action's pinned OpenCode 1.18.17 and requires
the action changes in PR #63. Updating the CLI alone, or retaining an older action
pin, does not enable explicit model registration or missing-model fallback.

### Provider CLI exits without a report

**Symptom**: The provider exits non-zero before producing a publishable validation report.

The action keeps provider stdout and stderr private because they may contain
prompts, fragment content, tool output, tokens, or raw API responses. Each
validation invocation uses a private directory, removed on script exit.
Nested validation tests that clean the historical shared `/tmp` transcript paths
cannot erase the running review's captured output.
It does not stream or upload those files. Instead, the job log emits one content-free
`Provider failure metadata` JSON object with allowlisted fields only:

- structured error name (or `unrecognized`)
- numeric HTTP status code, when present
- bounded verdict-field counts and fixed formatting hints when a completed report
  is rejected, so missing, duplicate and noncanonical fields can be distinguished
  without publishing the rejected text
- allowlisted machine error code, when present
- provider-declared retryability
- generic missing-field names and presence/count flags

Structured reviews also emit fixed `structured_*` error codes for incomplete tools,
competing verdict prose, missing read/final evidence, invalid verdict fields,
permission requests, other evidence failures, or local failures. These codes
contain no rejected content and do not change retry or acceptance policy.
Unexpected local failures also expose allowlisted phase and exception-category
labels, never exception messages, field names, paths or response bodies. They remain
terminal; the labels identify the last operation attempted, not a proven root cause.
Structured verifier failures additionally carry `verification_diagnostics`, at most
four allowlisted records per metadata event. Verdict-shape records contain counts
(capped at1,000) for status/critical fields and status locations (outcome, grounding,
other), plus a truncation flag; scans stop at1,048,576 characters. Tool-failure
records contain a fixed tool category, an error-string pattern category, grounding
argument shape (UUID/workspace-ID/invalid), and a truncation flag. Error-string
classification scans at most65,536 characters and is only a diagnostic hint, not
proof of an HTTP cause or input to retry/acceptance decisions. Missing expected
protocol fields also publish a fixed inspection stage and allowlisted field category
(e.g. assistant-header/completion or read-evidence/read-path). Unknown KeyError keys
map to `other`; exception names/values and arbitrary object keys are never copied.
The context is per invocation, not global. A second strict
publication allowlist rejects unknown keys, prose, invalid enum values and
unbounded counts. Queries, error messages, report text, filenames, URLs and UUIDs
are never exported. Valid FAIL/0, one terminal verdict, successful approved reads,
discovery, grounding and retry/fallback policies are unchanged.

Failed structured attempts are **not durably retained**. Session events are held
in memory; the OpenCode snapshot/cache/database live in a TemporaryDirectory that
is removed on return or exception. The shell truncates private stdout/stderr for
each attempt and removes its mode700 directory on exit. Only checked final reports
(or action-generated error metadata) can become artifacts. Encrypted final-report
export does not capture rejected attempts. The former “retained privately” log
message was misleading; operational logs now call the output ephemeral. The safe
metadata is emitted for each failed attempt before fallback can overwrite files.

For Ops PR142 run52115330263, the primary duplicate-status error and configured
fallback discovery-tool error are confirmed publicly, but their exact historical
content/cause was not retained. Artifact inventory contained sanitized stage
reports only. Synthetic tests reproduce both failure classes; they do not recover
or establish that historical cause. A reviewed immutable consumer pin and controlled
fresh hosted validation are required to collect new diagnostic evidence. Never
clear those failures by deleting competing statuses, accepting failed discovery,
changing models, exposing raw transcripts or bypassing grounding.

The controlled Ops142 run52119231770 rejected a missing expected protocol field
without enough shape information under the earlier diagnostic version. The new
stage/category mapping covers every dictionary-access group in the verifier and is
independently allowlisted by the public summarizer. It does not infer the historical
missing key. The pinned [OpenCode1.18.17 session schema](https://github.com/anomalyco/opencode/blob/v1.18.17/packages/schema/src/v1/session.ts)
permits incomplete Assistant timing/finish fields and failed tool states without
output. Incomplete assistants remain unreviewable and terminal; a failed approved
read without output remains blocking until a successful nonempty read of the same
file. Synthetic protocol tests verify both behaviors. No new retry or fallback is
permitted for a missing-field failure.

Denied-read provenance also compares UUIDs privately with the review prompt,
completed file reads and completed additional fragment output. These text labels
prove only string presence. Each input is capped at 1,048,576 characters and their
shared scan budget at 4,194,304; `diagnostic_limit` flags skipped oversized inputs. No identifiers,
content or access is exposed or granted, and failed grounding reads still block.

A failed read of an approved file must be followed by a successful, nonempty read
of that same file before the final report can be accepted. Correcting an invalid
line offset does not invalidate the whole review; unresolved reads, unapproved
paths, pending tools, permission requests and grounding failures still block it.
A denied attempt at a directory or nonexistent candidate path inside the snapshot
supplies no evidence and does not invalidate later approved reads. Unapproved files,
successful unapproved reads and paths outside the snapshot remain rejected.
Transcript failures distinguish identity, message ordering, final-object shape,
tool approval and path approval. Incomplete grounding logs only missing/failed
counts, an invalid-input flag and allowlisted reader error codes, never UUIDs or content.
The deterministic reader sends the configured `X-Workspace-Id` header, matching MCP
discovery, and still verifies the response fragment and workspace identities.

Messages, response bodies, response headers, URLs, tool output, and transcript
text are never included. Use the safe metadata to distinguish authentication,
rate-limit/server, context-window, model/configuration, and unknown failures.
If all identifying fields are missing, reproduce with the exact pinned action
and provider version rather than enabling raw transcript logging.

Also verify the Git Diff Setup section completed before provider execution:

```
🔍 Verifying Git Diff Setup
✅ Base ref available: origin/main
✅ Head ref available: origin/feature-branch
✅ Three-dot diff works: origin/main...origin/feature-branch
```

The execution header confirms the selected model and prompt size without
printing prompt content:

```
🤖 Running OpenCode CLI
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Model: openrouter/moonshotai/kimi-k2.5
Prompt size: XXXX bytes
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

For git-only diagnosis, run:

```bash
./scripts/test-git-diff.sh main feature-branch
```

### Git Diff Not Working

**Symptom**: Error messages like "revisions or paths not found" or AI reports inability to analyze changes

**Root Cause**: Git refs not properly fetched in GitHub Actions environment

**Automated Fix** (already implemented in v1.3.1+):

- Enhanced git setup with retry logic for both base and head refs
- Multiple ref format attempts (branch, tag, explicit refspec)
- Pre-flight validation that tests git diff before AI starts

**Manual Verification**:

```bash
# Run diagnostic script
./scripts/test-git-diff.sh <base-branch> <head-branch>

# Expected output:
# ✅ Base ref available: origin/main
# ✅ Head ref available: origin/feature
# ✅ Three-dot diff works
# 📊 5 files changed
```

**Common Mistake - Detached HEAD**:

If you're checking out with a specific SHA, this creates a detached HEAD state that breaks diff operations:

```yaml
# ❌ WRONG - Creates detached HEAD
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    ref: ${{ github.event.pull_request.head.sha }}
    fetch-depth: 0

# ✅ CORRECT - Let checkout handle the ref automatically
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    fetch-depth: 0  # This is all you need for PRs
```

**If you MUST use a specific ref**:

```yaml
# Option 1: Don't specify ref for PR workflows
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    fetch-depth: 0

# Option 2: Explicitly fetch both refs after checkout
- uses: actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1 # v7.0.1
  with:
    ref: ${{ github.event.pull_request.head.sha }}
    fetch-depth: 0

- name: Fetch branch refs
  run: |
    git fetch origin ${{ github.event.pull_request.base.ref }}:refs/remotes/origin/${{ github.event.pull_request.base.ref }}
    git fetch origin ${{ github.event.pull_request.head.ref }}:refs/remotes/origin/${{ github.event.pull_request.head.ref }}
```

### MCP Tools Not Available

**Symptom**: Error messages like `Tool "search_memory_fragments" not found in registry` or AI sees wrong tools (`search_file_content`, `read_many_files` instead of Usable Memory tools)

**Root Cause**: MCP server not receiving workspace-id context, so it returns generic tools instead of Usable-specific memory tools

**Solution** (Fixed in v1.6.0+):

The action now automatically passes `workspace-id` to the MCP server via the `x-workspace-id` header. Ensure you're using the latest version:

```yaml
- uses: flowcore-io/usable-pr-validator@v2.2.4
  with:
    workspace-id: '60c10ca2-4115-4c1a-b6d7-04ac39fd3938'  # Required!
```

**If using older versions**, update to v1.6.0+ or manually verify:

1. `workspace-id` input is provided in your workflow
2. Action passes `WORKSPACE_ID` environment variable to MCP setup
3. MCP settings include `x-workspace-id` header in configuration

**Expected MCP tools** when working correctly:

- `agentic-search-fragments`
- `search-memory-fragments`
- `get-memory-fragment-content` is deliberately excluded from both CLI configurations; the action-owned UUID-only HTTPS helper performs full reads and records them in a per-run ledger
- `explore-workspace-graph`
- `create-memory-fragment`
- `update-memory-fragment`

### Validation Fails Immediately

**Symptom**: Action fails before running Gemini

**Causes**:

- Prompt file not found
- Missing required secrets
- Invalid MCP configuration

**Solution**:

```bash
# Check prompt file exists
ls -la .github/prompts/

# Verify secrets are set
# Go to repo Settings → Secrets → Actions
```

### Report Not Extracted

**Symptom**: Warning about report extraction

**Cause**: AI didn't follow output format instructions

**Solution**: Strengthen prompt instructions:

```markdown
## CRITICAL OUTPUT INSTRUCTION
**YOU MUST START WITH:** `# PR Validation Report`
DO NOT include thinking process or explanations!
```

### API Rate Limit Errors

**Symptom**: 429 errors from AI API

**Solution**:

- Increase `max-retries` (automatic exponential backoff is built in)
- For OpenRouter: check your rate limits at [openrouter.ai](https://openrouter.ai)
- For Gemini: use Vertex AI (higher limits) and check Google Cloud quotas

### MCP Connection Failures

**Symptom**: Can't connect to MCP server

**Solutions**:

```yaml
# 1. Verify URL is correct
mcp-server-url: 'https://correct-url.com/api/mcp'

# 2. Check token is valid
# Ensure MCP_API_TOKEN secret is set

# 3. Test connectivity
curl -H "Authorization: Bearer $TOKEN" $MCP_URL
```

## 📊 Cost Estimation

### OpenRouter Pricing (default)

| Model | Input (per 1M tokens) | Output (per 1M tokens) | Typical PR Cost |
|-------|----------------------|----------------------|----------------|
| moonshotai/kimi-k2.5 | $0.45 | $2.25 | $0.02-0.10 |
| anthropic/claude-sonnet-4-5 | $3.00 | $15.00 | $0.15-0.75 |
| openai/gpt-4o | $2.50 | $10.00 | $0.10-0.50 |

**Estimate**: ~$0.02-0.10 per PR with moonshotai/kimi-k2.5 (default)

### Google Gemini Pricing (Vertex AI)

| Model | Input (per 1M tokens) | Output (per 1M tokens) | Typical PR Cost |
|-------|----------------------|----------------------|----------------|
| gemini-2.5-flash | $0.075 | $0.30 | $0.01-0.03 |
| gemini-2.0-flash | $0.10 | $0.40 | $0.02-0.05 |
| gemini-2.5-pro | $1.25 | $5.00 | $0.25-1.00 |

**Estimate**: ~$0.01-0.05 per PR with gemini-2.5-flash

### MCP Costs

MCP server costs vary by provider:

- **Usable**: Check pricing at usable.dev
- **Self-hosted**: Server infrastructure costs
- **Confluence**: Included in license

## 🔖 Versioning

This action follows [Semantic Versioning](https://semver.org/) and uses automated releases via [release-please](https://github.com/google-github-actions/release-please-action).

### Using Specific Versions

```yaml
# Moving compatibility alias (use only when centrally managed)
- uses: flowcore-io/usable-pr-validator@latest

# Specific provider-protected version (recommended)
- uses: flowcore-io/usable-pr-validator@v2.2.4

# Exact reviewed commit (strongest supply-chain binding; substitute the reviewed SHA)
- uses: flowcore-io/usable-pr-validator@<resolved-v2.2.4-commit-sha>

# Latest commit on main (not recommended for production)
- uses: flowcore-io/usable-pr-validator@main
```

### Version Strategy

- **Major (v1.x.x → v2.x.x)**: Breaking changes requiring user action
- **Minor (v1.0.x → v1.1.x)**: New features, backward compatible
- **Patch (v1.0.0 → v1.0.1)**: Bug fixes, backward compatible

Prefer an exact reviewed commit SHA, or an exact version when centralized update
automation is required. Publishing a version does not move `latest` automatically.
After representative consumer canaries pass, a maintainer must dispatch **Promote
latest validator alias** with the exact stable version and approve its protected
`validator-rollout` environment. This keeps moving-alias consumers on their last
approved validator until the company-wide rollout is deliberate.

## 🤝 Contributing

Contributions welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

All commits must follow [Conventional Commits](https://www.conventionalcommits.org/) for automated releases:

- `feat:` for new features
- `fix:` for bug fixes
- `docs:` for documentation
- `feat!:` or `BREAKING CHANGE:` for breaking changes

### Development Setup

```bash
git clone https://github.com/flowcore-io/usable-pr-validator.git
cd usable-pr-validator

# Test locally (requires act)
act pull_request -s OPENCODE_API_KEY="your-key-here" -s USABLE_API_TOKEN="your-token"
```

## 📜 License

MIT License - see [LICENSE](LICENSE) for details.

## 🙏 Acknowledgments

- [OpenCode](https://opencode.ai) CLI for multi-provider AI capabilities
- [OpenRouter](https://openrouter.ai) for unified model access
- Google Gemini for AI capabilities
- Model Context Protocol (MCP) community
- GitHub Actions ecosystem

## 📞 Support

- 🐛 [Report a bug](https://github.com/flowcore-io/usable-pr-validator/issues)
- 💡 [Request a feature](https://github.com/flowcore-io/usable-pr-validator/issues)
- 💬 [Discussions](https://github.com/flowcore-io/usable-pr-validator/discussions)

Made with ❤️ by [Flowcore](https://flowcore.io)

### Opt-in encrypted final-report diagnostics

Confidential consumers can keep `report-visibility: metadata-only` while exporting
an encrypted copy of the **validated final report** for an authorized recipient.
This is disabled by default. It does not export raw provider transcripts, change
verdicts, relax grounding, or retain plaintext after the action's cleanup.

Authorize this encrypted export before enabling it. Configure these inputs from
trusted workflow/repository variables, never PR-controlled content:

```yaml
with:
  report-visibility: metadata-only
  encrypted-report-recipient: ${{ vars.VALIDATION_RECIPIENT_CERTIFICATE }}
  encrypted-report-recipient-sha256: ${{ vars.VALIDATION_RECIPIENT_SHA256 }}
```

The recipient is one PEM X.509 RSA certificate (3072–8192 bits). The second input
is its independently verified SHA-256 DER fingerprint, 64 hexadecimal characters
without colons. Keep the corresponding private key **off the runner and out of
GitHub/repository files**. Certificate validity, fingerprint and key size are
checked; self-signed certificates are allowed because trust comes from the pinned
fingerprint, not a CA chain. OpenSSL 3.x is required when this option is enabled.

Before discarding its validated candidate, the action encrypts it as CMS DER
AuthEnvelopedData using AES-256-GCM and RSA-OAEP/SHA-256. It uploads only the
ciphertext as `<report-artifact-name>-encrypted`, with retention set to **one day**.
The ordinary artifact/comment obeys `report-visibility` unchanged. Opt-in
configuration/encryption failures fail the action without a plaintext fallback.
No encrypted artifact is produced when validation never yields a valid final
report. Reports that pass are also encrypted when enabled. Disable both inputs
when diagnosis is finished; repository administrators may delete artifacts early.
Retention does not revoke downloaded copies or the recipient's access.

Decrypt only on the authorized recipient's machine, with OpenSSL 3.x. A failed GCM
authentication can leave partial output; use a private temporary file and move it
only on successful exit:

```sh
umask 077
plain_tmp=$(mktemp)
if openssl cms -decrypt -binary -inform DER -in report.md.cms \
    -recip recipient.pem -inkey private.pem -out "$plain_tmp"; then
  mv "$plain_tmp" decrypted-report.md
else
  rm -f "$plain_tmp"
  exit 1
fi
```

Decrypted reports are untrusted model output, not commands or approval. Verify the
artifact's workflow/run/head provenance and investigate the cited code. Encryption
protects confidentiality and ciphertext integrity; it does not authenticate a
reviewer's identity or make a finding correct. Do not paste decrypted content into
public comments, logs, or a public validator PR.

### Pinned read arguments and pathless failures

OpenCode 1.18.17's [read parameters](https://github.com/anomalyco/opencode/blob/v1.18.17/packages/opencode/src/tool/read.ts)
require `filePath`; optional `offset`/`limit` are nonnegative integers. The
[tool wrapper](https://github.com/anomalyco/opencode/blob/v1.18.17/packages/opencode/src/tool/tool.ts)
decodes arguments before execution. The
[processor](https://github.com/anomalyco/opencode/blob/v1.18.17/packages/opencode/src/session/processor.ts)
starts pending calls with empty input and preserves the existing input on failure.
Thus a failed call can lack a usable path; that is not evidence of a successful read.
The action-owned prompt now supplies the pinned argument contract explicitly.

A missing/invalid path stays nonretryable and fail-closed, even if a later call
successfully reads another approved file. The verifier never infers the failed
call's target. Existing recovery for a known approved path still requires a later
successful nonempty read of that same file. Bounded protocol diagnostics distinguish
`read_status` (`error`/`completed`) and `input_shape` (`empty`, `nonobject`,
`missing_path`, `invalid_path`), with a second exact publication allowlist. No keys,
paths, error text or argument values are published. The controlled consumer failure
identified the path access, but did not establish its status or argument shape;
these source facts must not be presented as its proven historical cause.

The action-owned `grounding_fragment` tool advertises the reader's shared UUID
pattern and exact 36-character bounds, with only one required `uuid` property.
Instructions distinguish a verified fragment identity from workspace IDs, titles,
URLs and placeholders. Missing, non-object, extra-field, non-string and malformed
UUID arguments receive fixed validation messages; supplied keys/values are never
echoed. Every malformed call still enters the reader with an invalid sentinel and
writes a failed ledger entry before any request. Prefetch success and later reads
cannot clear it. This also closes the prior non-object adapter exception path that
could bypass that failed-read ledger entry. No failed grounding is forgiven.

Structured-mode prompt assembly selects the MCP `grounding_fragment` transport;
legacy clients retain the Python reader command. Previously the common prefetched
section advertised a shell command even while the structured driver denied shells.
A regression executes both generated transport branches and rejects the conflicting
command in structured mode. This is a reproduced instruction conflict, not proof
of what argument was supplied in a historical failed review.

Pinned OpenCode source tracing: `mcp/catalog.ts` converts the catalog schema to an
object and forwards `args || {}` to `client.callTool`; `session/tools.ts` applies
`ProviderTransform.schema` before wrapping execution and forwards the argument
object. The inspected `provider/transform.ts` paths do not rename `uuid`. The
credential-free `tests/structured_loopback.py` probe now asserts the actual
model-facing fragment UUID schema, after those transformations, against the adapter.
It runs in deterministic hosted CI with OpenCode 1.18.17 (install scripts disabled)
and local synthetic model/MCP servers, without provider/workspace credentials.
No historical malformed argument or successful live-model review is inferred from
this offline probe; its hosted result must pass before adoption.

The Linux offline probe installs `opencode-linux-x64-baseline@1.18.17` directly
with lifecycle scripts disabled, and invokes its native `bin/opencode` through
PATH. The `opencode-ai@1.18.17` npm command points to `bin/opencode.exe`, which
requires postinstall replacement; installing that wrapper with scripts disabled
left an unexecutable placeholder on Linux. This correction affects only the
credential-free probe, not production action client installation or review gates.


### Explicit structured completion

The action-owned structured object requires `report`, `completion`,
`incompleteReason` and `criticalFindings`. Completed reviews use `complete`/`none`; their exact report
verdict is final, including FAIL with zero critical issues. Words in report prose
never choose recovery. Missing or contradictory fields fail closed.

`incomplete`/`inspection_pending` with a parsed FAIL/0 report can request one
fresh, isolated review of the entire assigned stage on the same configured model.
The separately verified missing-changed-inspection case below shares this budget.
This is capped at two total sessions and respects `max-retries: 0` (one session).
The original caller hard timeout covers both; no completion-specific fallback or
outer retry is requested on exhaustion. No partial report/evidence is carried into
the fresh session. It must perform its own approved successful reads, and full
ledger grounding is required. A positive critical count, PASS+incomplete, denied
access, budget exhaustion, failed grounding, malformed report, identity mismatch
or failed/unapproved tool remains terminal. An exhausted completion attempt returns
fixed nonretryable `structured_review_incomplete`, never a report or fabricated PASS.

The real-client credential-free loopback now exercises incomplete then fresh
complete FAIL/0, genuine complete FAIL/0 with no retry, and terminal exhaustion for
both synthetic routes. Its test-program alarm is180seconds for the expanded matrix;
production review deadlines and model choices are unchanged. This protocol does
not certify model assertions or prove that a historical premature stop is fixed;
consumer hosted verification remains necessary after independent immutable review.

### Final read/output evidence diagnostics

`structured_read_or_final_missing` remains terminal and nonretryable for final
shape/input mismatches, complete FAIL/0 or positive findings without inspection.
Only the measured zero-finding missing-inspection case described below is routed
to the existing shared fresh-review budget before acceptance.
Its optional `verification_diagnostics.final_evidence` contains only four fixed
shape facts: `approved_changed_read` (boolean), `tool_count` (`zero`, `one`, or
`multiple`), `structured_output_only` (boolean), and `exact_input_match` (boolean).
The summarizer independently rejects extra fields, arbitrary strings and wrong
types. No report, path, tool arguments or identifier is published. These facts
locate a rejected acceptance condition; they do not infer a historical cause or
make an unread/forged report valid. Successful read, identity, tool status,
completion, final-object equality and grounding requirements are unchanged.

### Critical finding change attribution

Structured reviews require `criticalFindings` alongside the report and completion
fields. Its entry count must equal the declared critical count; zero (including
complete FAIL/0) uses an empty array. Each entry contains `path`, `line`,
`triggerPath`, `triggerLine`, `triggerKind` and a nonempty `causalPath` explanation. Both locations
must be approved snapshot lines actually returned by successful reads and cited
in the report using an exact path/line citation token (line 1 is not line 10/100,
and a suffix inside another path is not a citation). `triggerKind=added_modified`
requires an actual added/modified new-side hunk line. `deletion_boundary` instead
requires a deletion-only hunk boundary from the exact diff and inspection of the
surviving adjacent head line: `+N,0` selects current line N, or line 1 for `+0,0`.
The two kinds cannot substitute for one another; an arbitrary unchanged line in a
touched file is insufficient. The action supplies typed anchors as bounded data.
Whole deleted files and empty files lacking surviving inspectable head evidence
are currently unsupported and remain terminal/incomplete, never forced PASS or
fabricated current lines. `--no-renames` treats a rename as delete/add, so its new
path can be inspected and its actual additions used as typed change evidence.

This checks attribution evidence, not the truth of an attack or causal narrative.
The reviewer must still demonstrate how a changed caller/configuration/dependency
exposes an unchanged flaw. An unchanged legacy database envelope alone cannot be
reported as introduced by native invoice registration. A changed caller exposing
that envelope remains a valid blocking finding. Unsupported provenance rejects
with fixed `structured_finding_*` codes; it never drops entries, rewrites FAIL,
automatically retries a positive finding or accepts incomplete grounding. Existing
completion recovery applies only to its original zero-finding incomplete state.

The synthetic real-client probe exercises the new nested schema with a valid
critical finding, preserves a deletion-only removed-authorization finding, and
rejects an uninspected trigger, in addition to preserving
complete FAIL/0, explicit incomplete recovery and exhaustion. These are offline
synthetic-provider sessions, not successful live provider reviews.

### Incomplete review failure classification

`structured_review_incomplete` now supplies fixed
`verification_diagnostics.completion_failure`: `reason` is one of the existing
structured reasons (`inspection_pending`, `access_denied`, `budget_exhausted`,
`grounding_unavailable`, or the action-measured `missing_changed_inspection`); `attempts_used` is 1 or 2; and `recovery_used` is a
consistent boolean. The reason is the reviewer's declared completion state, not
proof of an actual permission denial, elapsed deadline or ledger failure. In
particular, declared `budget_exhausted` is distinct from the shell deadline.

This distinguishes designated unfinished-inspection exhaustion from declared hard
blockers without exporting private reports, paths, arguments or arbitrary reason
text. The second publication allowlist rejects unknown fields, wrong types and
inconsistent counts. MAX_RETRIES=0 still permits one attempt; otherwise completion
recovery remains capped at two total attempts within the existing shared shell
deadline. All actual identity/read/final/grounding failures and genuine complete
FAIL/0 or positive findings retain their existing behavior. No retry, timeout,
model or source scope changes are made by these diagnostics; the separate measured-inspection recovery is described below.

### Authoritative missing changed-file inspection

The action supplies a bounded list of approved changed-file candidates for the
assigned-stage inspection. A final object with valid identity, tool shape, exact
input parity and valid report but **no successful changed-file read** cannot be
accepted. Only complete PASS/0 or explicitly unfinished inspection FAIL/0 with
an empty critical manifest and no read-error history can use one fresh same-model
whole review under the existing shared two-attempt cap/deadline. Its prior attempt
contributes no inspection evidence. Complete FAIL/0, positive critical findings,
malformed completion/manifest and actual read/discovery/identity/grounding errors
remain terminal. Exhaustion is nonretryable with measured reason
`missing_changed_inspection`, distinct from model-declared completion reasons.

This recovery shares the original budget with explicit unfinished inspection;
it is not an additional retry allowance. A fresh accepted attempt must independently
read approved changed source, satisfy all provenance/final checks and pass grounding
again. MAX_RETRIES=0 disables this fresh attempt. The pinned-client probe exercises
no-read PASS rejection/recovery/exhaustion and verifies that complete FAIL/0 and
positive findings are never discarded to obtain PASS.

The submitted finding schema also couples trigger path, line interval and kind to
the action's exact verified diff ranges. A touched-but-unchanged line is not an
advertised trigger. Added lines and deletion boundaries remain distinct choices;
unchanged source locations still require a real changed causal trigger. This is
input validation, not finding recovery or automatic withdrawal. The independent
inspection/provenance/count/verdict checks still reject forged or mixed findings.
The generated schema is bounded to 256 KiB and fails closed above that budget.
The pinned-client loopback verifies that the exact generated schema reaches the
native StructuredOutput tool; hosted proof is required before consumer adoption.


### Published infrastructure-error eligibility

`published-error-advisory-eligible` is an opt-in caller-policy signal, not a
passing verdict. It is true only when Run Validation produced explicit `error`,
`complete` grounding and a ready report, its normal/encrypted (if requested)
artifacts uploaded, the configured `update`/`new` PR comment succeeded, and cleanup
succeeded. Missing/unknown/skipped signals deny eligibility; comment-mode `none`
does not qualify. Setup failures skip normal validation and cannot qualify.
The signal is emitted after cleanup and before the unchanged fail-on-critical
step. Default action failure behavior is unchanged, including completed FAIL/0.
Callers must separately enforce security FAIL verdicts, missing/unknown outputs,
incomplete grounding, setup and publication failures. Any ERROR treated advisory
must be displayed as **INCOMPLETE REVIEW**, never PASS. No parser, provider,
inspection, read, finding, grounding or retry behavior changes with this output.
