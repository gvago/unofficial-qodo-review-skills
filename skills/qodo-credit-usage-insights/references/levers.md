# Cost levers: recommendation → portal setting

Every recommendation the analyzer emits maps to a setting in the Qodo portal's
**Configuration** page. Each one can be set for the whole workspace or overridden for a
single repository. Change a repository's setting when only that repo is flagged.

Names in the billing data differ from the names in the portal:

| Billing data (`reviewMode`) | Portal review mode | Cost seen in one workspace |
|---|---|---|
| `lite` | Fast | lowest |
| `standard` | Balanced | about 4x Fast |
| `extended` | Deep | about 2.5x Balanced |
| `skip` | (Auto skipped the PR) | ~0 |

Auto mode lets Qodo pick Fast, Balanced or Deep per PR, and skip trivial ones.

## `cap_depth_at_balanced`

- **Setting:** Review mode → keep **Auto**, and set the effort range's upper bound to
  **Balanced** (config key `review_effort_range`, upper = `balanced`). Auto keeps
  skipping trivial PRs and picking Fast for small ones. It just never escalates to Deep.
- Choosing fixed **Balanced** instead also works, but it turns off Fast and Skip for that
  repo, which can cost more on small PRs.
- **Trade-off:** Deep reviews look further across the codebase. Keep Deep on repos where
  its findings are relied on, such as security-sensitive or core services.

## `cut_re_review_loops`

Re-reviews come from two places, and the analyzer reports which one dominates
(`auto_triggered_share`). The settings below are on the **Workflow** tab of the
portal's configuration.

- **Mostly automatic:** **Review every push** is probably on (it is by default). It
  re-runs the review on every new commit, whatever the **Code review trigger** says.
  Turn **Review every push** off, keep the trigger on **Published PRs**, and request a
  re-review on demand with `/agentic_review` when the author is ready. Changing only
  the trigger does not stop per-push reviews.
- **Mostly requested:** people or coding agents request a review after every fix. Ask
  agents to batch all fixes from one review round, then request one re-review. A coding
  agent can also cap review requests per PR (for example, at most 2 re-reviews before a
  human looks).
- Keep **follow-up reviews focus only on new changes** on (`enable_incremental_review`,
  the default). It keeps each re-review smaller.
- **Draft PRs:** **Draft and published PRs** reviews a PR when it is first opened as a
  draft and again when it is published. Use **Published PRs** unless drafts really need
  feedback. With **Review every push** on, draft pushes are reviewed too.

## `fast_or_auto_review_off`

- **Setting:** for that repository, set **Review effort mode** to **Fast**, or set the
  **Code review trigger** to **Manual only** and request reviews on demand with
  `/agentic_review`.
- Fast only saves when the repo isn't already mostly Fast (`already_fast`) and the
  estimate (`fast_mode_monthly_credit_change`) is negative. A positive value means
  Fast would cost more.
- Turning automatic review off saves at most `monthly_credits_if_off`, the repo's
  automatic runs. Reviews people then request by hand still cost credits.
- These repos usually hold config, manifests, or bot-generated changes. Confirm with
  the repo's owners that nobody relies on their reviews before turning automatic review
  off.

## Outlier PRs

PRs with 10 or more reviews are almost always agent fix loops or long-lived branches.
Open the top few and check what kept triggering reviews. The fix is usually one of the
`cut_re_review_loops` levers above.
