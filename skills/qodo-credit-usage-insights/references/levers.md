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
(`auto_triggered_share`):

- **Mostly automatic:** the **Automatic code review** trigger is probably set to re-run
  on every push (`automatic_code_review = per_commit`). Set it to run when the PR is
  published (`published`) and request a re-review on demand (`/review`) when the
  author is ready.
- **Mostly requested:** people or coding agents request a review after every fix. Ask
  agents to batch all fixes from one review round, then request one re-review. A coding
  agent can also cap review requests per PR (for example, at most 2 re-reviews before a
  human looks).
- Keep **follow-up reviews focus only on new changes** on (`enable_incremental_review`,
  the default). It keeps each re-review smaller.
- **Draft PRs:** if the trigger includes drafts (`draft_and_published`), every draft push
  is reviewed and the review runs again when the PR is marked ready. Use `published`
  unless drafts really need feedback.

## `fast_or_auto_review_off`

- **Setting:** for that repository, set Review mode to **Fast**, or set **Automatic
  code review** to **Disabled** and request reviews on demand.
- These repos usually hold config, manifests, or bot-generated changes. Confirm with
  the repo's owners that nobody relies on their reviews before turning automatic review
  off. Fast mode is the safe default.

## Outlier PRs

PRs with 10 or more reviews are almost always agent fix loops or long-lived branches.
Open the top few and check what kept triggering reviews. The fix is usually one of the
`cut_re_review_loops` levers above.
