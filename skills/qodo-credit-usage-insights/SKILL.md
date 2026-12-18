---
name: qodo-credit-usage-insights
description: "Use when a Qodo admin asks where their review credits go, why usage spiked, how long their credits will last, or how to cut Qodo spend without hurting review quality. Exports the workspace's credit usage through the portal's billing API, then ranks per-repository recommendations (tune Deep effort selection, cut re-review loops via push hygiene and workflow settings, Fast mode or automatic review off), each with an estimated monthly saving and the change to make. Read-only. Not for reviewing pull requests or changing portal settings."
license: Apache-2.0
metadata:
  author: gvago
  variant: workflow
  version: 1.1.0
---

# qodo-credit-usage-insights

Answers "where are our Qodo credits going, and what should we change?" with numbers
from the workspace's own billing data. It never changes a setting: it hands the admin a
ranked list of changes, the estimated saving of each, and where to make it.

## Boundaries

- Read-only. Never change portal configuration, and never call any non-GET endpoint.
- Never ask for the API key, and never print, log, save or type it into a command or
  the chat. The user sets `QODO_API_KEY` beforehand, from a secret manager or a
  protected environment; the scripts read it from there.
- The key only goes to an https host under `qodo.ai`. The fetch script refuses any
  other `QODO_API_BASE`, doesn't follow redirects, and never sends the key to a host
  named in an error response.
- Exports hold PR URLs, repository names and people's emails. They are written
  owner-only. Keep them on the user's machine, don't read `reviews.*` or
  `analytics.json` into your context, and don't paste rows into chats or tickets
  unless the user asks.
- Savings are estimates from past usage. Say so, and say they overlap.

## Prerequisites

- Python 3.9+ (stdlib only, nothing to install).
- A Qodo API key belonging to the account's **billing owner**. The usage breakdown
  refuses other users, and the per-person split also allows the org owner.
- `QODO_API_KEY` already set in the environment by the user.
- On a single-tenant deployment, also set `QODO_API_BASE` to the portal host with `app.`
  replaced by `qodo-platform.` (`app.acme.st.qodo.ai` → `https://qodo-platform.acme.st.qodo.ai`).
  If the key belongs to a tenant and `QODO_API_BASE` isn't set, the fetch script stops
  and names the tenant host; confirm with the user that it's their tenant before
  they set it.
- Optional: the contract's price per credit, to show dollars.

## Workflow

`<skill-dir>` is the directory containing this file.

1. **Pick the period.** Default to the start of the current credit cycle through
   tomorrow (the end date is exclusive). At most 366 days.
2. **Export:**
   ```bash
   python3 <skill-dir>/scripts/fetch_usage.py --start YYYY-MM-DD --end YYYY-MM-DD --out ./qodo-usage
   ```
   The script reads `QODO_API_KEY` (and `QODO_API_BASE` if set) from the environment.
   It writes `balance.json`, `analytics.json`, `recent.json`, `reviews.json`,
   `reviews.csv` and, last, `meta.json`. If the server truncates a period even in
   small slices, it stops without writing; suggest a shorter range. If it stops:
   - **HTTP 401:** the key was rejected. Ask the user to check that it's current,
     copied whole, and for this host.
   - **HTTP 403:** the key works but the server refused the data; the usage breakdown
     is limited to the billing owner. Tell the user that, without guessing further.
   - Don't retry with other credentials.
3. **Analyze:**
   ```bash
   python3 <skill-dir>/scripts/analyze_usage.py --in ./qodo-usage [--usd-per-credit 0.0098]
   ```
   This refuses an export whose files don't match its `meta.json` (an interrupted or
   mixed run), and writes `report.md` (for people) and `insights.json` (for you).
4. **Explain.** Read only `insights.json` and `references/levers.md`, then give the user:
   - **The headline:** monthly spend, the trend in `weekly_pr_review_credits`, the
     balance, and the runway (`runway.days_left_at_recent_rate`, from all credit use in
     `runway.recent_sample`). A runway of 0 means the pool is used up: lead with that.
     Also lead with the runway if it ends before `runway.cycle_end`. When it is null,
     give the balance and `runway.runway_unavailable_reason`.
   - **The top 3 to 5 recommendations by saving.** For each: the repository, the workflow
     or portal change (from `levers.md`), the estimated monthly saving, and the trade-off.
     A null saving means the data can't price it: say "unknown", don't guess.
     Group one repo's recommendations together.
   - **Outlier PRs** (`outlier_prs`) when they hold a large share of credits
     (`outlier_pr_credit_share`): name the top few as examples of review loops.
   - **What the data can't tell:** whether a repo's findings are valuable, and who
     authored a PR when `person_attribution_share` is low.
5. **Protect review quality before recommending cuts.**
   - **`tune_effort_selection`:** Present the calculated saving as a rough scenario
     estimate based on observed Balanced averages (as if every Deep run ran at Balanced),
     not a guaranteed upper bound: actual savings from prompt refinement or tier changes
     may be lower or higher depending on PR size and complexity. Recommend keeping Review
     effort at **Up to Deep** (the default) and refining the effort-selection prompt and
     repo instructions first so Qodo picks Deep for high-risk changes. Only mention
     lowering the ceiling to **Up to Balanced** as a fallback for low-risk repos where
     the team confirms Deep isn't needed.
   - **`cut_re_review_loops`:** Do not recommend turning **Review every push** off.
     Recommend fixing push hygiene instead: have coding agents and developers batch all
     fixes from a round and verify/review them locally before pushing once, provide full
     PR context including the ticket link and cross-repo PRs/branches, and verify
     incremental follow-up reviews are still on. Note that setting the trigger to
     **Published PRs** avoids the draft-opening review, but with **Review every push**
     enabled, later pushes to a draft PR are still reviewed; teams wanting fewer draft
     reviews should hold pushes locally until ready.
   - **Triage findings against the PRD/spec (see `references/levers.md`):** Deferral is
     never the default. Always fix correctness bugs, security issues and security
     hardening, data-integrity issues, broken edge cases in the changed behavior, and
     regressions in the current PR. Defer out-of-scope new capabilities, optional
     ergonomics, or broader refactors only when they do not leave the current change
     defective or insecure, and only with explicit human sign-off plus a recorded
     follow-up ticket or PR. For trivial documentation/cosmetic nits or anything
     ambiguous, fix in the current batch or ask a human; coding agents must never
     self-defer review findings.
   - **`fast_or_auto_review_off`:** Don't recommend turning a repo off on the numbers
     alone. This means "cheap, high-volume, little Deep review". Suggest Fast mode first
     only when `fast_mode_monthly_credit_change` is negative (a saving). If the repo is
     `already_fast`, or Fast would cost more, say so. Suggest automatic review off only
     after the repo's owners confirm nobody relies on its reviews, and present
     `monthly_credits_if_off` as an upper bound: reviews people then request by hand
     still cost credits.

## Tuning

The thresholds are constants at the top of `scripts/analyze_usage.py`, and the report
records the values used in `insights.json` → `thresholds`. Change them when a customer's
shape differs, for example a monorepo with one repository holding all the spend.

## Self-test

```bash
python3 <skill-dir>/scripts/analyze_usage.py --selftest
python3 <skill-dir>/scripts/fetch_usage.py --selftest
```
