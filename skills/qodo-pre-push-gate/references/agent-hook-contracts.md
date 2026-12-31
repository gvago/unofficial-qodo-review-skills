# Agent hook contracts used by the gate

Checked on 2026-12-18 against each vendor's current docs and installed builds: Claude Code 2.1.345, Codex CLI 0.178.0, Antigravity CLI (`agy`) 1.6.0, and Qodo CLI 2.13.0. Hook schemas change between releases, so check the linked page again before you change the adapter.

## Claude Code — <https://code.claude.com/docs/en/hooks>

- Config: `hooks.PreToolUse[]` in `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`, managed policy settings, or a plugin's `hooks/hooks.json`. Admins can set `allowManagedHooksOnly`.
- Matcher `Bash|PowerShell`. stdin carries `tool_name`, `tool_input.command` and `cwd`. `$CLAUDE_PROJECT_DIR` is available to the command. A hook that exits non-zero (other than 2) is a non-blocking error, so the installed command prints the deny JSON itself when the gate cannot run and the input looks like a `git push`; other commands continue.
- Deny: exit 0 with `{"hookSpecificOutput":{"hookEventName":"PreToolUse","permissionDecision":"deny","permissionDecisionReason":"..."}}`. Claude sees the reason. Exit 2 with the reason on stderr is equivalent.
- Hooks also fire for tool calls made by subagents.

## Codex — <https://developers.openai.com/codex/hooks>

- Config: `hooks.json` at `/etc/codex/`, `$CODEX_HOME/`, or a trusted project's `.codex/`. The same hooks can be declared inline under `[hooks]` in `config.toml`, or as managed hooks in `requirements.toml` (`allow_managed_hooks_only`). Hooks are on by default (`[features] hooks`).
- Non-managed hooks must be **reviewed and trusted** in `/hooks` before they run. On startup, Codex prompts **Hooks need review** when new or changed hooks exist, and the gate is listed as **Qodo pre-push gate** (its `statusMessage`). Untrusted hooks are skipped silently in `codex exec`. Hook-denied commands are missing from `codex exec --json` output, so read the session rollout in `~/.codex/sessions/` for evidence. Trust is tied to the hook's hash, so changing the hook needs a new review. `--dangerously-bypass-hook-trust` skips this for a single run (testing only).
- Matcher `^Bash$`. It covers shell and unified exec (`exec_command`). stdin carries `tool_name: "Bash"`, `tool_input.command` and `cwd`.
- Deny: the same `hookSpecificOutput.permissionDecision: "deny"` shape as Claude Code. The legacy `{"decision":"block"}` and exit 2 + stderr also deny. `ask`, `continue` and `stopReason` are unsupported for PreToolUse and fail open.
- Codex docs call tool hooks "a useful guardrail, not a complete enforcement boundary."

## Antigravity — <https://antigravity.google/docs/hooks>

- Config: `.agents/hooks.json` in the workspace (needs workspace trust) or `~/.gemini/config/hooks.json`. The file is a map of named hooks: `{"qodo-push-gate": {"PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": "...", "timeout": 30}]}]}}`. The CLI, App, IDE and ACP clients share these locations. Inspect with `/hooks`.
- stdin (camelCase): `toolCall.name == "run_command"`, `toolCall.args.CommandLine`, `cwd` and `workspacePaths`.
- Deny: **exit 0** with `{"decision":"deny","reason":"..."}`. User and workspace hooks **fail open** on a non-zero exit, a timeout or invalid JSON. That is why the adapter always exits 0 and prints a decision, including on internal errors. The default timeout is 30 s.
- The hook process does not start in a documented working directory, so the installer writes an absolute script path.

## Qodo review result fields the gate relies on

From `qodo review status <operation-id> --json` (Qodo CLI 2.13.0):

- `findings[]` (`id`, `title`, `action_level`, `category`). Observed levels: `action_required`, `remediation_recommended`, `informational`.
- `finding_state.{complete, introduced[], still_open[], resolved[], dismissed[]}`. Open = introduced + still_open.
- `meta.coverage.complete` and `meta.analysis.mode`.
- `meta.run.snapshot.{base_sha, commit_sha, tree_sha}`. `tree_sha` is the git tree of the reviewed snapshot. It equals `HEAD^{tree}` for a clean commit review.
- Results are retained for about 1 hour after completion, so record soon after collecting. Exit codes: 0 finished, 2 still running, 1 failed or expired.

Qodo does not document native lifecycle hooks. This gate is customer-side orchestration around the documented `qodo review` CLI and the qodo-review skill.
