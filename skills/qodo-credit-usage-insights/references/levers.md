# Cost levers: recommendation → workflow and portal changes

Every recommendation the analyzer emits maps to workflow practices, review prompts, or
settings in the Qodo portal's **Configuration** page. Portal settings can be set for the
whole workspace or overridden for a single repository. Change a repository's setting when
only that repo is flagged.

The goal is to cut wasted spend without hampering review quality. Prefer fixing push
hygiene, PR context, and effort-selection prompts over blunt caps or turning off review
coverage.

Names in the billing data differ from the names in the portal:

| Billing data (`reviewMode`) | Portal review mode | Cost seen in one workspace |
|---|---|---|
| `lite` | Fast | lowest |
| `standard` | Balanced | about 4x Fast |
| `extended` | Deep | about 2.5x Balanced |
| `skip` | (Qodo skipped the PR) | ~0 |

Review effort mode is an **up to** ceiling, not a fixed mode (there is no separate Auto
toggle). Fast is always included, and Qodo automatically selects Fast, Balanced, or Deep
per PR up to the configured ceiling (and skips trivial PRs).

## `tune_effort_selection`

- **First choice (keep quality):** Keep Review effort at **Up to Deep** (the default).
  Qodo knows how to pick the effort level per PR up to that ceiling, and you can refine
  when it escalates to Deep using the effort-selection prompt and repository instructions.
  Inspect recent Deep PRs on this repo to see why Qodo escalated (for example, noisy
  diffs, generated files, or broad instructions) and tighten the guidance so Deep runs on
  genuinely risky or complex changes rather than routine ones.
- **Estimated saving:** The number reported by the analyzer is a **scenario estimate**
  priced from observed Balanced averages (as if every Deep run had run at Balanced), not
  a guaranteed upper bound. Because Deep and Balanced PRs often differ in size and
  complexity, actual savings from prompt refinement or tier changes can be lower or
  higher than that estimate.
- **Fallback only (low-risk repos):** Only if the repo's owners confirm they do not rely
  on Deep findings, lower the Review effort ceiling to **Up to Balanced**
  (`review_effort_range`, upper = `balanced`). Qodo still skips trivial PRs and picks
  Fast for small ones, and never escalates to Deep.
- **Trade-off:** Hard-capping depth removes Deep's deeper cross-codebase analysis. Keep
  Deep available on security-sensitive and core services.

## `cut_re_review_loops`

Re-reviews come from two places, and the analyzer reports which one dominates
(`auto_triggered_share`). Do **not** recommend turning **Review every push** off: turning
it off risks letting follow-up commits slip through unreviewed. Fix what causes repeated
pushes instead.

- **Fix push hygiene (especially for coding agents):** When `auto_triggered_share` is
  high, the usual culprit is coding agents (or contributors) pushing commit-by-commit
  during fix loops. Update agent instructions and team habits to:
  - Batch all fixes from a review round into one push once fixes are complete, rather
    than pushing after each finding.
  - Verify and, when helpful, run a local review of those fixes before pushing so
    incomplete changes don't trigger extra PR review cycles, CI wait time, and reviewer
    notifications.
  - Cap automated agent fix loops per PR (for example, at most 2 review rounds before a
    human looks).
- **Give full PR context on the first push:** Include the **ticket link**, spec/intent,
  and for multi-repo work the cross-repo intent plus related PRs and branches in other
  repos. Missing context drives false positives and extra re-review rounds.
- **Avoid scope creep during fix rounds:** Follow **Triaging findings without scope
  creep** below so out-of-scope additions don't balloon a PR into extra review cycles.
- **Mostly requested:** When people or coding agents invoke `/agentic_review` after every
  small edit, apply the same batching rule: finish all fixes from the round, then request
  one re-review.
- **Check incremental follow-up reviews (Workflow tab):** Confirm **follow-up reviews
  focus only on new changes** (`enable_incremental_review`) is still on. It is on by
  default, but if someone turned it off, every follow-up push re-reviews the whole PR.
- **Draft PRs (Workflow tab):** **Draft and published PRs** reviews a PR when opened as a
  draft and again when published. Setting the trigger to **Published PRs** avoids that
  initial draft-opening review, but while **Review every push** stays on, later pushes to
  a draft PR are still reviewed. For teams that want fewer draft reviews without
  disabling per-push coverage, batch or postpone pushes locally until the PR is ready for
  review rather than relying on the **Published PRs** trigger alone.

## `fast_or_auto_review_off`

- **Setting:** for that repository, lower the **Review effort mode** ceiling to **Fast**,
  or set the **Code review trigger** to **Manual only** and request reviews on demand
  with `/agentic_review`.
- Fast only saves when the repo isn't already mostly Fast (`already_fast`) and the
  estimate (`fast_mode_monthly_credit_change`) is negative. A positive value means
  Fast would cost more.
- Turning automatic review off saves at most `monthly_credits_if_off`, the repo's
  automatic runs. Reviews people then request by hand still cost credits.
- These repos usually hold config, manifests, or bot-generated changes. Confirm with
  the repo's owners that nobody relies on their reviews before turning automatic review
  off.

## Triaging findings without scope creep

Code review often surfaces valid improvements outside the original PRD or spec, and
blindly implementing everything in the same PR expands scope (new logic, new functions,
new tests), introduces new edge cases, and drives extra review rounds. Deferral is never
the default response to review findings; follow this rule:

- **Fix in this PR:** correctness bugs, security issues and security hardening,
  data-integrity issues, broken edge cases in the changed behavior, and regressions.
- **Defer only with human sign-off and a recorded follow-up ticket or PR:** out-of-scope
  new capabilities, optional ergonomics, or broader refactors outside the agreed PRD/spec
  that do not leave the current change defective or insecure.
- **Trivial documentation/cosmetic nits or ambiguous items:** fix in the current batch if
  trivial, or ask a human before deferring. Coding agents must never self-defer review
  findings without explicit human confirmation.

## Outlier PRs

PRs with 10 or more reviews are almost always agent fix loops or long-lived branches.
Open the top few and check what kept triggering reviews. The fix is usually one of the
`cut_re_review_loops` steps above.
