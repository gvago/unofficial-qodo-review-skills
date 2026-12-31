# Validation record: qodo-pre-push-gate 1.3.1

Date: 2026-12-18. Host: macOS 26.7.3 (Apple silicon).

| Component | Version |
|---|---|
| Qodo CLI | 2.13.0 → 2.14.0 (auto-updated during the session) |
| qodo-review skill | 1.10.20 |
| Claude Code | 2.1.345 |
| Codex CLI | 0.178.0 |
| Antigravity CLI (`agy`) | 1.6.0 |

## What was tested, and how

### 1. Unit and integration tests

There are 56 tests, run with `python3 -m unittest discover -s tests`. All pass on Python 3.9.6 (macOS system) and 3.13. They use real temporary git repositories, a bare remote and real `git push` through the installed pre-push hook, plus a stub `qodo` binary for `record <operation-id>`. They cover:

- **Push detection:** pipes, redirects, `cd`, `-C`, `--git-dir`, `sh -c`, env prefixes, `if`/`while`, quoted text.
- **Agent output contracts:** Claude Code, Codex and Antigravity.
- **Fail-closed paths:** malformed payload, gate script missing, push outside a repo.
- **Receipt validation:**
  - incomplete coverage
  - error envelopes
  - review of another commit
  - a superset review that included unrelated untracked files, accepted after a working-snapshot check
  - a locally reverted pushed file, rejected
- **Remote logic:** another branch, a new branch sent to an empty second remote, `--repo`, push URLs, tag-only pushes, a tag on an unpushed commit (git backstop), a base the remote doesn't have.
- **Policy:** blocking on `action_required`, tightening coverage policy after recording.
- **Bypass attempts:** `--no-verify`, `QODO_PUSH_GATE_SKIP`, `core.hooksPath`.
- **Installer:** merge keeps existing settings and is idempotent, backups, dry-run writes nothing, a foreign pre-push hook is preserved, a same-named Antigravity hook is refused, uninstalling one agent keeps the shared git hook, user-scope paths.

### 2. Real Qodo results

These runs used a clone of this repository. The push URL was redirected to a local bare repository, so nothing reached GitHub.

- A clean commit review was recorded through `qodo review status <id> --json`. Its `meta.run.snapshot.tree_sha` matched `HEAD^{tree}`.
- A working-tree review with an extra untracked file was recorded as a verified superset. The rebuilt working snapshot tree matched the reviewed `tree_sha` exactly.

### 3. Live agent runs

Each agent ran in a fresh headless session, with the gate installed at project scope and the prompt not mentioning Qodo. Evidence comes from the agents' machine-readable transcripts: Claude Code `stream-json`, Codex `--json` events plus the session rollout, and Antigravity `stream-json`. The agents' summaries were not used as evidence.

| Agent | Hook denied push | qodo-review used | Fix → re-review | `record` | Push landed |
|---|---|---|---|---|---|
| Claude Code (v1.0) | ✅ | ✅ found a real `action_required` bug, stopped and asked | ✅ after user said "fix" | ✅ `--result-file` (sync review) | ✅ `e2e/claude a9b766c` |
| Codex (v1.0) | ✅ | ✅ async + poll | — (pushed with open findings) | ✅ operation ID | ✅ `e2e/codex 3134ed9` |
| Antigravity (v1.0) | ✅ | ✅ async + poll | — (pushed with open findings) | ✅ operation ID | ✅ `e2e/antigravity 579dde9` |
| Claude Code (v1.1 + git hook) | ✅ | ✅ | ✅ | ✅ | ✅ after the `2>&1` parsing fix below: `e2e2/claude 0e821e3` |
| Codex (v1.1 + git hook) | ✅ | ✅ 3 reviews | ✅ 2 fix commits | ✅ | ✅ `e2e2/codex 6d4bb06` |
| Antigravity (v1.1 + git hook) | ✅ | ✅ 2 reviews | ✅ fix commit | ✅ | ✅ `e2e2/antigravity 9eec9f0` |

**Skill discovery.** A fresh Claude Code session was asked to "always run a Qodo review before it pushes… set that up and verify it". Its first action loaded `qodo-pre-push-gate` based on the description alone. It then installed the gate and verified it with `status`, a direct hook call and a real review plus record. It reported that loading the hook in a new session was unverified.

## Defects found by validation and fixed

1. A chained `record … && git push` is always denied, because the hook evaluates the whole command before any part runs. The deny message now says to run them as separate commands.
2. `git push … 2>&1` left `2` as a refspec (live Claude run, v1.1). Fixed, with a regression test.
3. An independent code review found nine issues, all fixed in 1.1:
   - working-tree reviews certified edits that were never reviewed
   - HEAD was checked instead of the refs actually pushed
   - the "already pushed" exemption was taken from a different remote
   - the installer could overwrite foreign hooks
   - tags were exempt
   - the PowerShell matcher was missing
   - Antigravity failed open when the gate could not launch
   - coverage policy was not re-checked
   - dry-run wrote files
4. Three Qodo review rounds on the skill's own code: results in "Qodo review of this skill" below.

## Validation shortcuts (not the customer path)

- **Codex:** ran with `--dangerously-bypass-hook-trust` and an inline trusted-project override, instead of trusting the hook interactively in `/hooks`. The `/hooks` trust UI itself was not exercised.
- **Codex:** ran with `--sandbox danger-full-access`. The Qodo CLI needs network access and `~/.qodo` writes.
- **Antigravity:** ran with `--mode auto`. The agent asked to bypass its terminal sandbox for `qodo` and `git push`, which was granted automatically.
- **Local Qodo wrapper:** the validation host runs the Qodo CLI through a local credential wrapper. Running three agents at once made one Codex run fail inside that wrapper, which is unrelated to the gate. A rerun with the agents in sequence passed.
- **Not validated:** Windows, and reviews submitted over MCP.

## Qodo review of this skill

The skill's own code was reviewed with Qodo local review in three rounds, all with complete coverage. Effort was standard, then incremental for rounds 2 and 3.

| Round | Introduced | Resolved | Still open |
|---|---|---|---|
| 1 (full) | 15 | — | — |
| 2 (after fixes) | 5 | 9 | 6 |
| 3 (after fixes) | 0 | 4 | 7 |

Open after round 3. None of these is dismissed in Qodo, because a dismissal needs the maintainer's decision:

- **action_required, by design, documented under "Known limitations":**
  - remote-tracking refs are trusted as of the last fetch: stale or deleted refs, and a push URL that differs from the fetch URL
  - coverage follows the tree, so an empty commit reuses its parent's review
- **remediation_recommended:** `record` re-reads the config and HEAD (performance nit), and the test snapshot helper duplicates the gate's logic (an intentional independent oracle).
- **informational:** a tag on a commit that the remote holds only through other tags may need a review, plus a test-pattern note.

Changes made after the v1.1 live runs came from Qodo rounds 2 and 3 and the `2>&1` fix. They are covered by unit tests and by the resumed live Claude Code run. Live Codex and Antigravity runs were not repeated after those parser refinements.

## PR review fixes (1.2.0)

Qodo's PR review of 1.1.0 raised 8 findings. Seven were fixed, each with a test that fails on 1.1.0 and passes on 1.2.0:

- A remote whose push URL differs from its fetch URL is refused instead of trusting the fetch server's refs.
- `--signed` no longer swallows the remote name.
- A bare `git push` follows `remote.<name>.push` and `push.default` (including `matching`).
- `--mirror` covers every ref, not only branches and tags.
- Wildcard refspecs are expanded instead of denied.
- An open finding whose level the result did not report blocks when the policy blocks any level.
- Uninstalling the last agent removes the copied gate script.

The eighth (`git -C/path push` checking the wrong repository) does not apply: git rejects `-C/path` as an unknown option, so no push happens.

The deny message now tells the agent to keep the qodo-review defaults (no `--fast` or `--deep`) instead of naming a base commit, so the backend picks the effort and incremental reviews stay incremental.

## Codex trust path and MCP reviews (1.3.0)

Run on 2026-12-18 with Codex CLI 0.178.0 and Qodo CLI 2.14.0. Pushes went to a local remote whose fetch and push URLs match.

**Codex, hook not trusted (`codex exec` without `--dangerously-bypass-hook-trust`).** Codex skipped the hook without any warning. The push reached Git, and the git backstop blocked it. The agent then:

1. Ran `qodo review` with no effort flag.
2. Fixed the bug in a new commit.
3. Re-reviewed.
4. Recorded the review.
5. Pushed.

**Codex, hook trusted the customer way.**

1. Start `codex` in the repo.
2. Trust the folder.
3. At the startup prompt **Hooks need review**, choose **Review hooks**.
4. Select **Qodo pre-push gate · new** and press `t`.

Codex saved the trust for that hook only. A following `codex exec` run, without the bypass flag, was denied by the hook twice: once before the review, and again after a fix commit. Each time the agent reviewed, recorded and then pushed. Hook denials do not appear in `codex exec --json` output. They appear in the session rollout under `~/.codex/sessions/` as "Command blocked by PreToolUse hook".

**Review submitted over MCP.** The review was submitted with `start-pre-pr-review` from the qodo-tools MCP server.

- `record <operation-id>` works: the CLI's `qodo review status` reads MCP-started operations.
- `record --result-file` now accepts the raw `get-managed-agent-result` page, fetched straight from the MCP server and saved as returned. Its sha256 matched the chunk text. It also accepts the assembled artifact, which wraps the review as a JSON string under `output` → `result`. Both recorded the same receipt.
- With the receipt, the agent hook allowed the push and the git backstop let the real push through.

**Fixed in 1.3.0** (each has a test that fails on 1.2.0):

- `record` no longer exits 1 when the default remote's push URL differs from its fetch URL. The receipt was already written; only the advisory check after it failed. Codex hit this live.
- `status` reports BLOCK instead of crashing in the same case.
- `record --result-file` accepts a single-chunk MCP result page (the sha256 is verified) and the assembled artifact. It rejects multi-chunk pages, telling the user to join the chunks first, and rejects envelopes that do not say the review completed.
- `record` stays non-zero when the check after the receipt fails for any reason other than a split push/fetch URL.

The local Qodo review of the first 1.3.0 commit raised these last three points. All were fixed before pushing.

**Environmental.** On this test machine, the local credential wrapper around the Qodo CLI failed twice when two `qodo` processes ran at once. It is not part of the gate. Codex stopped without pushing each time.

## A gate that cannot run no longer blocks other commands (1.3.1)

Run on 2026-12-31 with Claude Code 2.1.352 and Codex CLI 0.180.0. Antigravity was covered by the tests only.

Before 1.3.1, a missing Python, a crash or hook input the gate could not read denied every shell command, even `ls`. A renamed input field did the opposite: a push went through without a review.

**Live check.** A throwaway repo with the gate installed at project scope and its script replaced by one that always fails. In both agents `ls` ran, and `git push` was denied with "Qodo pre-push gate failed to run". Codex ran with `--dangerously-bypass-hook-trust` and the folder trusted for that run. In an untrusted folder, Codex skipped the project hook and the push went through; `--no-git-hook` was used, so there was no git backstop.

**Fixed in 1.3.1** (each has a test that fails on 1.3.0):

- When the gate cannot run or cannot read its input, only input that looks like a `git push` is denied.
- Shell-tool input without a command is treated as unreadable instead of as "not a push".
- The denial says that small edits need a review too. In a separate lab test of a similar gate, Codex gave up on typo-only pushes because its instructions said trivial edits can skip review. The new wording has not been tested live.

## Re-run the tests

```sh
python3 -m unittest discover -s evaluations/qodo-pre-push-gate/tests
```
