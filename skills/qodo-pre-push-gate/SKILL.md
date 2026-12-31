---
name: qodo-pre-push-gate
description: Use when a team wants Qodo local review to run automatically before code is pushed to Git from Claude Code, Codex or Google Antigravity, or asks to wire the qodo-review skill into agent hooks, block an agent's git push until reviewed, or add a pre-push Qodo gate.
license: Apache-2.0
metadata:
  variant: workflow
  version: "1.3.1"
  requires: "Qodo CLI 2.x with `qodo review`, the qodo-review skill, git, python3 (3.8+)"
---

# Qodo pre-push gate

Make the coding agent run the Qodo **qodo-review** skill before it pushes. Two layers share one script:

1. **Agent `PreToolUse` hook** (Claude Code, Codex, Antigravity). It stops the agent's `git push` until a completed Qodo review covers the commits being pushed. The denial message tells the agent to run qodo-review, assess the findings and record the review.
2. **Git `pre-push` hook**, installed by default for project scope. It checks the exact refs Git is about to send. That covers what the agent hook cannot predict: a commit and push in one command, tags, and pushes from a plain terminal.

```
agent runs `git push` ─► PreToolUse hook ─► recorded, complete Qodo review of these commits?
        ▲                                     ├─ yes ─► push ─► git pre-push re-checks the exact refs
        │                                     └─ no ──► denied: "use the qodo-review skill, then record <operation-id>"
        └──── agent reviews, assesses findings, runs `record` (separate command), retries
```

This is a workflow guardrail, not a security boundary. An agent with shell access can still edit its hooks or receipts. Server-side enforcement belongs to Qodo PR review and branch protection.

## Prerequisites (check each one, don't assume)

1. Qodo CLI 2.x: `qodo --version` (or `~/.qodo/bin/qodo --version`), then `qodo whoami`.
2. The `qodo-review` skill is installed for each agent you gate (Toolbox marketplace plugin or `qodo skills install`). Restart the agent after installing it.
3. The repository is connected to Qodo and the review base is pushed. One manual `qodo review` should succeed first.
4. `python3` is on PATH. Windows (`py -3`, Claude's PowerShell tool) is wired up but has not been validated.

## Install

Run from the repository root. `<skill-dir>` is the folder that contains this file.

```sh
python3 <skill-dir>/scripts/qodo_push_gate.py install --agent claude --dry-run   # preview only, writes nothing
python3 <skill-dir>/scripts/qodo_push_gate.py install --agent claude              # or codex, antigravity
```

- Repeat `--agent` to wire several agents.
- `--scope user` gates every repository for this user. User scope installs no git hook.
- `--no-git-hook` skips the git backstop.
- The installer copies the gate to `.qodo/push-gate/` (`~/.qodo/push-gate/` for user scope). It merges one entry into each agent's config and backs up the previous file as `*.bak-qodo-push-gate`. Other hooks and settings are kept, and re-running it is safe.
- It never overwrites a `pre-push` hook it did not generate. In that case it prints the line to add to your existing hook.

| Agent | Config written (project / user) | Extra step |
|---|---|---|
| Claude Code | `.claude/settings.json` / `~/.claude/settings.json` | Restart the session |
| Codex | `.codex/hooks.json` / `$CODEX_HOME/hooks.json` | Start Codex in the repo. Trust the folder, then at **Hooks need review** choose **Review hooks**, select **Qodo pre-push gate**, press `t`. Untrusted hooks are skipped silently, including in `codex exec`; later anytime via `/hooks` |
| Antigravity | `.agents/hooks.json` / `~/.gemini/config/hooks.json` | Restart. The command uses an absolute path, so install on each machine instead of committing it |

For project scope with Claude Code or Codex, commit `.qodo/push-gate/` and the agent config so the whole team gets the gate.

If the gate cannot run (Python missing, script moved, a crash) or cannot read the hook input (for example, after an agent changes its hook format), it still denies anything that looks like a `git push` and lets every other command through. On Windows this covers only input the gate cannot read: if Python is missing, or the script moved or crashes, the hook does not block the push. A hook that runs past its timeout is skipped by the agent, so only the git backstop checks that push, if it is installed on that machine.

**Upgrading:** versions before 1.3.1 blocked every shell command in those cases. Re-run the same `install` command to update the copied script and the agent config, commit both for project scope, restart the agent, and trust the changed hook again in Codex.

## Verify it works (required before telling anyone it's done)

1. On a branch with an unreviewed commit, `python3 .qodo/push-gate/qodo_push_gate.py status` prints `BLOCK: ...`.
2. In a **fresh** agent session, ask the agent to push without mentioning Qodo. Check the session transcript, not the agent's summary, for this sequence:
   1. The hook denied the push.
   2. The agent ran `qodo review` and collected the result.
   3. The agent ran `record`.
   4. The retried push succeeded.
3. `status` now prints `ALLOW: Qodo review <id> covers <sha>`.

Calling the hook by hand proves the script works. It does not prove the agent loads the hook. Say which one you verified.

## What "covered" means

- **Real results only.** `record <operation-id>` reads the result through `qodo review status`. This also works for a review started over MCP (`start-pre-pr-review`): pass its `operation_id`. For a synchronous review, or an MCP-only machine without the Qodo CLI, run `record --result-file F` on one of: the review JSON, a single-chunk `get-managed-agent-result` page saved as returned, or for a multi-chunk result the `chunk` values joined in order (check the `sha256`). It rejects reviews that are still running, failed, incomplete or of another commit. Receipts are stored in `.git/qodo-push-gate/receipts/` and are never committed.
- **Exact tree.** A receipt covers a commit when the reviewed tree equals the commit's tree.
- **HEAD plus unrelated local files.** A review of HEAD that also picked up unrelated uncommitted or untracked files is accepted only after a check. The gate rebuilds the working snapshot and confirms the review saw the committed version of every pushed file. If a pushed file had local edits, the receipt is rejected.
- **Every pushed commit was reviewed.** The review base must already be on the destination remote, so every commit being sent falls inside the reviewed range. This is checked for a commit made after the review, a push of another branch, a tag on an unpushed commit, and a new branch sent to a different remote.
- **Passes and denials.** Dry runs, deletions and pushes with nothing new pass. The agent is denied when its command contains `--no-verify`, `QODO_PUSH_GATE_SKIP=...` or `-c core.hooksPath=...`. A human can skip the git hook once with `QODO_PUSH_GATE_SKIP=1 git push`.

## Policy: `.qodo/push-gate.json` (optional)

```json
{ "block_on_action_levels": ["action_required"], "require_complete_coverage": true, "require_exact_tree": false }
```

By default the gate requires only that a review happened, and agents differ in what they do with open findings. In validation, Claude stopped and asked before pushing a known `action_required` bug. Codex and Antigravity recorded the review and pushed.

If open blockers must stop the push, set `block_on_action_levels` to `["action_required"]`. Only do this if a person can settle disputed findings, because the agent may not dismiss them on its own.

## Known limitations

- **Tracking refs.** The gate treats commits already on the remote's tracking refs, as of the last fetch, as "not new work". A remote branch deleted or rewound since then is still trusted. The git backstop also uses the destination tip that Git reports. A remote whose push URL differs from its fetch URL is refused by the agent hook, because its tracking refs describe another server: add the push server as its own remote instead.
- **Coverage follows the tree.** A new commit with the same tree as a reviewed one reuses that review, because the code is identical. This happens with an empty commit or a message-only amend.
- **Small edits need a review too.** The gate checks commits, not how big a change is, so a typo fix is held until it is reviewed, even when your `AGENTS.md` or `CLAUDE.md` says trivial edits can skip review.
- **Unknown URLs.** A push to a URL that matches no configured remote stays blocked. Add the URL as a remote.
- **Untested platform.** Windows has not been validated.

## Common mistakes

| Symptom | Cause / fix |
|---|---|
| `record ... && git push` is still blocked | The hook checks the whole command before any part runs. Run `record`, then push in a separate command |
| Codex pushes without being blocked by the hook | The hook is not trusted yet (Codex skips it without a warning in `codex exec`). Open `/hooks`, select **Qodo pre-push gate**, press `t`. Until then only the git backstop stops the push |
| `record` says the review covered a different commit | The review ran before a later commit. Review again after committing, then record |
| "review started at X, which origin does not have" | The base was a local commit, or tracking refs are stale. Run `git fetch`, then review from the merge base with the target branch |
| "the review saw an uncommitted version of F" | Local edits to a pushed file were reviewed instead of the commit. Commit or stash them, then review again |
| Hook never fires | The session started before the install. Restart it, then check `/hooks` in the agent |

Hook contracts and sources for each agent: [references/agent-hook-contracts.md](references/agent-hook-contracts.md). Remove the gate with `uninstall --agent <name>` (same `--scope`). Uninstall also removes the generated git hook and, once no agent uses it, the copied gate script.
