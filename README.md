# Unofficial Qodo Review Skills

Community-authored [agent skills](https://code.claude.com/docs/en/skills) shaped for
**Qodo review**, the skills agent that discovers `SKILL.md` files in a repo and
emits review findings driven by their rules.

> **Unofficial.** Not affiliated with or endorsed by Qodo. These are community adaptations.

> **What you need to run them.** The skills themselves are Apache-2.0 and free to
> copy, adapt, and redistribute (see `LICENSE` and `NOTICE`). Acting on them is not:
> they are executed by Qodo's skills agent during PR review, which requires an active
> paid Qodo subscription on a plan that includes the skills agent. Check your plan
> before adopting these. Nothing here changes what your Qodo subscription covers.

These skills are **starting points**, adapted from existing open-source projects or built
for customer initiatives. Tune the rules to your codebase and conventions before relying on
them; any performance figures published by the upstream projects describe those projects,
not these adaptations.

## How Qodo review uses these

Qodo review can find these skills in two ways: imported into the workspace's Review
Standards, or discovered from these directories at a repo root:

```
.qodo/skills/  .claude/skills/  .cursor/skills/  .agents/skills/  skills/
```

An imported skill runs in one of two modes:

- **Rules mode**: the skill is split into individual rules and each rule is checked
  against the change. Fits atomic, mandatory policies.
- **Steering mode**: the whole `SKILL.md` is available to the review agent, which reads
  the frontmatter `description` and opens the skill when the change matches. Fits
  conditional, judgement-based or procedural guidance.

That means a review skill must:

- declare a `description` that reads as a **review lens**: the kind of diff it applies
  to, the review question it answers, what it flags, and when to skip it,
- contain **concrete, quotable checks** the agent can cite for a changed line, with
  steps for finding the evidence,
- assume **no execution**: the agent can read the repository but cannot run builds,
  tests, linters or deployments.

To convert an existing skill or ruleset (for example one written for Claude Code or
Cursor) into this shape, use [`qodo-review-skill-doctor`](skills/qodo-review-skill-doctor/SKILL.md).

## Available skills

| Skill | Purpose |
|-------|---------|
| [`behavioral-contract-review`](skills/behavioral-contract-review/SKILL.md) | Reviews lifecycle invariants and destructive scope, semantic consistency with shared helpers/APIs, effective regression tests, and prose/code behavior drift. Includes evidence requirements and clean-case exclusions. [Setup guide and example reviews](https://github.com/gvago/unofficial-qodo-review-skills/releases/tag/behavioral-contract-review-v1.0.0). |
| [`coordinated-config-implementation-review`](skills/coordinated-config-implementation-review/SKILL.md) | Steering lens: inspect linked or same-ticket companion PRs before claiming a cross-repository implementation is missing; retain integration and rollout risks. |
| [`lean-implementation-review`](skills/lean-implementation-review/SKILL.md) | Steering lens for teams that want lean, efficient code and accept a noisier review: the same DB, flag or HTTP read repeated in one request (including inside helpers), several calls where a batch call exists, a second query that only re-fetches rows a first query found, one read per item in a loop, a fix or speed-up applied to one path while a sibling keeps the old code, error handling that matches message text, code the repository or standard library already provides, unused options, one-use abstractions and near-duplicate blocks. Reports findings even when behaviour is correct. Language-neutral. Set it to **steering** mode. Evaluation fixtures and results: [`evaluations/lean-implementation-review/`](evaluations/lean-implementation-review/). Inspired by [ponytail](https://github.com/DietrichGebert/ponytail) (MIT). |
| [`terraform-review`](skills/terraform-review/SKILL.md) | Flags Terraform/OpenTofu diff issues: identity churn (missing `moved` blocks, `count` index churn), secrets in outputs and state, features above the declared `required_version` floor, unsafe destroy/state ops, hardcoded IDs for managed resources. Written as quotable checks for steering mode. Adapted from [antonbabenko/terraform-skill](https://github.com/antonbabenko/terraform-skill) (Apache-2.0). |
| [`apex-review`](skills/apex-review/SKILL.md) | Flags Salesforce Apex/SOQL diff issues: governor-limit operations per loop iteration (including through helper classes), missing sharing declarations and access-mode enforcement, SOQL injection, hardcoded IDs, single-record trigger assumptions. Written as quotable checks for steering mode. Rules derived from the [PMD Apex ruleset](https://github.com/pmd/pmd) (BSD-2). For *writing* SF code, see Salesforce's official [sf-skills](https://github.com/forcedotcom/sf-skills). |
| [`test-scenario-patterns`](skills/test-scenario-patterns/SKILL.md) | Classifies every added or changed test scenario against an approved pattern catalog (TP-01..TP-06) and always emits a `PATTERN-LEDGER` record, so a clean review still states which pattern each scenario matched. Template catalog; replace with your own patterns. |
| [`clang-format`](skills/clang-format/SKILL.md) | Reviews changed C/C++ formatting against the repository's committed `.clang-format`, cites stable local `CF-*` rule IDs and exact rule text, and does not claim formatter execution. Rules mode suits it (atomic, mandatory checks); use steering only to apply its exclusions and context. Evaluation prompts: [`evaluations/clang-format/`](evaluations/clang-format/). Adapted from [Jamie-BitFlight/claude_skills](https://github.com/Jamie-BitFlight/claude_skills/tree/main/plugins/clang-format/skills/clang-format) (MIT). |
| [`linux-kernel-review`](skills/linux-kernel-review/SKILL.md) *(suite)* | Linux kernel patch review: one orchestrator plus eight lens skills covering change intent, execution flow, resource lifecycle, locking/concurrency, security, driver/hardware, per-subsystem invariants, and a false-positive/severity gate. Adapted from [Sashiko](https://github.com/sashiko-dev/sashiko)'s review protocol (Apache-2.0) and [masoncl/review-prompts](https://github.com/masoncl/review-prompts) (MIT). See below. |
| [`commit-message-review`](skills/commit-message-review/SKILL.md) | Verifies the commit message against the diff: claim/code mismatches, unmentioned user-visible behavior changes, vague messages on non-trivial diffs, implausible ticket references. |
| [`design-doc-conformance`](skills/design-doc-conformance/SKILL.md) | Checks the implementation against design documents committed in the repo (`docs/design*.md`, `docs/adr/*.md`) or a wired context repo: contradictions cited to the doc line, new public interfaces absent from the design. Stays silent when no docs exist. |
| [`appsec-compliance-review`](skills/appsec-compliance-review/SKILL.md) | Enforces an organization's written AppSec policy on changed application code: authentication/authorization on sensitive endpoints, injection, SSRF, debug/test code reachable in production, hardcoded secrets. Reports per-rule coverage so an unevaluated rule is never a silent skip. Template: swap the five rules for your own and keep the review contract. Set it to **steering** mode (its false-positive gate differs per rule). Evaluation fixtures: [`evaluations/appsec-compliance-review/`](evaluations/appsec-compliance-review/). |
| [`accessibility-review`](skills/accessibility-review/SKILL.md) | Enforces the diff-checkable WCAG 2.2 AA success criteria on changed UI code: text alternatives, semantic structure, name/role/value on custom widgets, keyboard access, focus visibility/management, form labels and errors, color-only information, link purpose, autoplay media, pointer alternatives and target size, predictable interactions, page language/title, literal-color contrast, label-in-name, status messages. Explicitly defers rendered-page checks (cascade contrast, runtime focus order, screen reader behavior) to runtime scanners. Rules mirror [WCAG 2.2](https://www.w3.org/TR/WCAG22/). Rules mode suits it (atomic, mandatory checks); use steering only to apply its exclusions and context. Evaluation fixtures: [`evaluations/accessibility-review/`](evaluations/accessibility-review/). |

### The `linux-kernel-review` suite

Nine skills that work together. The orchestrator routes a kernel diff through the lenses;
`kernel-review-discipline` is always applied last as the false-positive gate.

| Skill | Sashiko stage | Lens |
|-------|---------------|------|
| [`linux-kernel-review`](skills/linux-kernel-review/SKILL.md) | orchestration | Router + shared low-noise contract |
| [`kernel-change-intent`](skills/kernel-change-intent/SKILL.md) | 1-2 | Design soundness, UAPI breakage, commit-message-vs-code |
| [`kernel-execution-flow`](skills/kernel-execution-flow/SKILL.md) | 3 | Control flow, error paths, NULL, uninitialized values |
| [`kernel-resource-lifecycle`](skills/kernel-resource-lifecycle/SKILL.md) | 4 | Leaks, UAF, refcounts, async teardown symmetry |
| [`kernel-locking-concurrency`](skills/kernel-locking-concurrency/SKILL.md) | 5 | Races, deadlocks, RCU, barriers (findings must name both racing contexts) |
| [`kernel-security-audit`](skills/kernel-security-audit/SKILL.md) | 6 | OOB, integer overflow, TOCTOU, info leaks, privesc |
| [`kernel-driver-hardware`](skills/kernel-driver-hardware/SKILL.md) | 7 | Registers, DMA, barriers, IRQ, device state machines |
| [`kernel-subsystem-guides`](skills/kernel-subsystem-guides/SKILL.md) | shared context | Trigger table → 67 per-subsystem invariant guides ([masoncl/review-prompts](https://github.com/masoncl/review-prompts), MIT) |
| [`kernel-review-discipline`](skills/kernel-review-discipline/SKILL.md) | 9-10 | False-positive gate + severity calibration, **always applied last** |

Sashiko's stages 8 and 11 (dedup, LKML report rendering) are pipeline mechanics that the
Qodo platform performs natively, so only their reasoning rules were kept. Kernel severity
maps to review severity as Critical/High → action required, Medium → recommended,
Low → informational.

The suite is steering-ready (2.0.0): each skill has a description that gates on the kind of
kernel diff and states its review question, ID'd checks (`I1`, `F2`, `L4`, `C1`, `S2`, `H2`,
`G2`, `D3`, ...) with **Check** / **How to find** / **Consequence** lines, changed-line
anchoring for evidence in unchanged files (callers holding locks, teardown paths), and its
own "What NOT to flag" list. Treat the checks as a starting point to tune against your tree.

For the full kernel suite, copy **all nine** `linux-kernel-review`/`kernel-*` folders, the
orchestrator and discipline gate assume the lenses are present. Eval fixtures (a buggy vs
fixed demo driver with expected findings) live outside the skill folders, in
[`evaluations/linux-kernel-review/`](evaluations/linux-kernel-review/).

## Workflow skills (agent chores, not review lenses)

These run in your coding agent (Claude Code, Codex, Antigravity, Qodo Command) as tasks, not in the review pipeline:

| Skill | Purpose |
|-------|---------|
| [`qodo-review-skill-doctor`](skills/qodo-review-skill-doctor/SKILL.md) | Rewrites an existing skill, rule file or checklist (Claude Code or Cursor skills, `AGENTS.md`/`CLAUDE.md` sections, linter rulesets, or a Qodo review skill that misses findings) into a Qodo review skill: a description that gates on the diff, quotable checks with search steps and consequences, changed-line anchoring for cross-file evidence, exclusions, and a rules-vs-steering recommendation. Includes a linter: `python3 skills/qodo-review-skill-doctor/scripts/lint_review_skill.py --selftest`. Evaluation design and fixtures: [`evaluations/qodo-review-skill-doctor/`](evaluations/qodo-review-skill-doctor/). |
| [`guideline-distiller`](skills/guideline-distiller/SKILL.md) | Turns a prose style guide or team-conventions doc into atomic, enforceable review rules (one detectable violation per rule), flags conflicting/identical/overlapping rules, and quarantines aspirational prose for human review. |
| [`toml-portal-migration-audit`](skills/toml-portal-migration-audit/SKILL.md) | Audits a repo's `.pr_agent.toml` against a portal-managed settings map and proposes a removal-only diff so the portal becomes the single source of truth. Unknown keys are marked for deploy-team confirmation, never guessed. |
| [`qodo-credit-usage-insights`](skills/qodo-credit-usage-insights/SKILL.md) | Answers "where do our Qodo credits go and what should we change?": exports the workspace's usage through the portal billing API (billing owner's API key), then ranks per-repository recommendations (tune Deep effort selection, cut re-review loops via push hygiene and workflow settings, Fast mode or automatic review off), each with an estimated monthly saving and the change to make, plus credit runway and outlier PRs. Read-only, Python stdlib only. Self-tests: `python3 skills/qodo-credit-usage-insights/scripts/analyze_usage.py --selftest` and `python3 skills/qodo-credit-usage-insights/scripts/fetch_usage.py --selftest`. |
| [`qodo-calibrate-rules`](skills/qodo-calibrate-rules/SKILL.md) | Calibrates the severity of every active Qodo rule in a workspace as one reviewable, reversible batch: exports the rules through the Qodo CLI, proposes a severity per rule from an editable rubric (13 taxonomy tags plus a keyword guard that blocks silent demotion of security/data rules), hands the admin a checklist or browser page to approve, skip, or override each row, applies only the approved rows, re-reads the workspace to verify, and can revert the whole run from its receipt. Fixes the common noise source of imported rules defaulting to `error`. Requires the Qodo CLI (logged in, workspace admin) and Node 20+, no npm install. Self-tests: `node --test 'skills/qodo-calibrate-rules/scripts/test/*.test.mjs'`. Authored by Jonathan Klick (Qodo), MIT, vendored at 0.8.0. |
| [`qodo-recommend-reviewer`](skills/qodo-recommend-reviewer/SKILL.md) | Requests a PR reviewer from Qodo's merged-PR history: whoever authored the most past PRs touching the same files (excluding the PR author and bots). Runs by hand with `--dry-run`, or as a GitHub Actions job that ships disabled until a client adds a Qodo API key. See its Setup section. Unofficial demo. |
| [`qodo-pre-push-gate`](skills/qodo-pre-push-gate/SKILL.md) | Makes Claude Code, Codex or Google Antigravity run the Qodo `qodo-review` skill before pushing. It installs a `PreToolUse` hook that denies the agent's `git push` until a completed Qodo local review covers the commits being pushed, plus a git `pre-push` backstop that checks the exact refs. The denial tells the agent to review, assess the findings, record the review and retry. Merges into existing agent settings, fails closed, offers optional policy to block on open `action_required` findings, and uninstalls cleanly. A workflow guardrail, not a security boundary. Requires the Qodo CLI, the `qodo-review` skill and Python 3.8+ (stdlib only). Live-validated on all three agents: [`evaluations/qodo-pre-push-gate/`](evaluations/qodo-pre-push-gate/VALIDATION.md). Tests: `python3 -m unittest discover -s evaluations/qodo-pre-push-gate/tests`. |

## Usage

Drop a skill folder into one of the scanned directories of the repo you want reviewed , 
e.g. copy `skills/terraform-review/` into your project's `skills/` (or `.qodo/skills/`).
The Qodo skills agent discovers it on the next review.

```bash
# from the repo you want reviewed
git clone https://github.com/gvago/unofficial-qodo-review-skills /tmp/uqrs
cp -R /tmp/uqrs/skills/terraform-review skills/terraform-review
```

## Attribution

`terraform-review` is a PR-review adaptation of
[**terraform-skill**](https://github.com/antonbabenko/terraform-skill) by
**Anton Babenko** (Apache-2.0). The original is a *coding* skill; this variant flips the
contract and rule framing toward *reviewing a diff*. Reference files under
`skills/terraform-review/references/` are reproduced from the source under the same license.

`clang-format` is a PR-review adaptation of the
[**clang-format skill**](https://github.com/Jamie-BitFlight/claude_skills/tree/main/plugins/clang-format/skills/clang-format)
by **Jamie-BitFlight** (MIT). It converts the original configuration and tooling workflow
into a diff-only Qodo review lens. Bundled reference and template files are reproduced under
the upstream MIT license.

The `linux-kernel-review` suite adapts the review protocol of
[**Sashiko**](https://github.com/sashiko-dev/sashiko) (Linux Foundation, Apache-2.0) , 
its 11 reviewer-persona stages repackaged as diff-review skills. The subsystem guides and
discipline references are reproduced from
[**masoncl/review-prompts**](https://github.com/masoncl/review-prompts) by
**Chris Mason** (MIT, see [THIRD_PARTY_LICENSE-masoncl-review-prompts](THIRD_PARTY_LICENSE-masoncl-review-prompts)).
Sashiko's Rust infrastructure (lore/NNTP ingestion, worktrees, webhooks, UI) was deliberately
not converted, the Qodo platform provides ingestion, consolidation, and rendering.

`qodo-calibrate-rules` is vendored from
[**qodo-calibrate-rules**](https://github.com/qodo-se/qodo-calibrate-rules) by
**Jonathan Klick** (MIT, see [skills/qodo-calibrate-rules/LICENSE](skills/qodo-calibrate-rules/LICENSE)),
upstream `main` at 305215e plus the fixes proposed upstream in
[qodo-se/qodo-calibrate-rules#5](https://github.com/qodo-se/qodo-calibrate-rules/pull/5) (test)
and [#6](https://github.com/qodo-se/qodo-calibrate-rules/pull/6) (workspace binding, pre-write drift
check, URL allowlist, classifier prompt hardening, cmd.exe quoting, malformed-export refusal).

## License

[Apache License 2.0](LICENSE).
