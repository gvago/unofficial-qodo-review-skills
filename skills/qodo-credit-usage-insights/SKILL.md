---
name: qodo-credit-usage-insights
description: Use when a Qodo admin asks where their review credits go, why usage spiked, how long their credits will last, or how to cut Qodo spend. Exports the workspace's credit usage through the portal's billing API, then ranks per-repository recommendations (cap review depth, cut re-review loops, Fast mode or automatic review off), each with an estimated monthly saving and the exact portal setting to change. Read-only.
license: Apache-2.0
metadata:
  author: gvago
  variant: workflow
  version: 1.0.0
---

# qodo-credit-usage-insights

Answers "where are our Qodo credits going, and what should we change?" with numbers
from the workspace's own billing data. It never changes a setting: it hands the admin a
ranked list of changes, the estimated saving of each, and where to make it.

## Boundaries

- Read-only. Never change portal configuration, and never call any non-GET endpoint.
- Never print, log or save the API key. Pass it only through `QODO_API_KEY`.
- Exports hold PR URLs, repository names and people's emails. Keep them on the
  user's machine, and don't paste rows into chats or tickets unless the user asks.
- Savings are estimates from past usage. Say so, and say they overlap.

## Prerequisites

- Python 3.9+ (stdlib only, nothing to install).
- A Qodo API key belonging to the account's **billing owner**. The usage breakdown
  refuses other users, and the per-person split also allows the org owner.
- On a single-tenant deployment, the API host is the portal host with `app.` replaced
  by `qodo-platform.` (`app.acme.st.qodo.ai` → `https://qodo-platform.acme.st.qodo.ai`).
  The fetch script also follows the redirect the default host returns for a tenant's key.
- Optional: the contract's price per credit, to show dollars.

## Workflow

`<skill-dir>` is the directory containing this file.

1. **Pick the period.** Default to the start of the current credit cycle through
   tomorrow (the end date is exclusive). At most 366 days.
2. **Export:**
   ```bash
   QODO_API_KEY=... [QODO_API_BASE=https://qodo-platform.<tenant>.st.qodo.ai] \
     python3 <skill-dir>/scripts/fetch_usage.py --start YYYY-MM-DD --end YYYY-MM-DD --out ./qodo-usage
   ```
   This writes `meta.json`, `balance.json`, `analytics.json`, `reviews.json` and
   `reviews.csv`. If it stops with an HTTP 401 or 403, the key's user isn't the billing
   owner: say so and stop. Don't retry with other credentials.
3. **Analyze:**
   ```bash
   python3 <skill-dir>/scripts/analyze_usage.py --in ./qodo-usage [--usd-per-credit 0.0098]
   ```
   This writes `report.md` (for people) and `insights.json` (for you).
4. **Explain.** Read `insights.json` and `references/levers.md`, then give the user:
   - **The headline:** monthly spend, the trend in `weekly_pr_review_credits`, and the
     runway (`runway.days_left_at_recent_rate`). Lead with the runway if it ends before
     `runway.cycle_end`.
   - **The top 3 to 5 recommendations by saving.** For each: the repository, the setting
     to change (from `levers.md`), the estimated monthly saving, and the trade-off.
     Group one repo's recommendations together.
   - **Outlier PRs** (`outlier_prs`) when they hold a large share of credits
     (`outlier_pr_credit_share`): name the top few as examples of review loops.
   - **What the data can't tell:** whether a repo's findings are valuable, and who
     authored a PR when `person_attribution_share` is low.
5. **Don't recommend turning a repo off on the numbers alone.** `fast_or_auto_review_off`
   means "cheap, high-volume, little Deep review". Suggest Fast mode first, and suggest
   automatic review off only after the repo's owners confirm nobody relies on its reviews.

## Tuning

The thresholds are constants at the top of `scripts/analyze_usage.py`, and the report
records the values used in `insights.json` → `thresholds`. Change them when a customer's
shape differs, for example a monorepo with one repository holding all the spend.

## Self-test

```bash
python3 <skill-dir>/scripts/analyze_usage.py --selftest
```
