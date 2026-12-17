#!/usr/bin/env python3
"""Turn a fetch_usage.py export into ranked, per-repo cost recommendations.

Reads meta.json, balance.json, analytics.json, recent.json and reviews.json from --in,
checks them against the hashes in meta.json (so a half-written export is refused), and
writes insights.json and report.md next to them, owner-only. Stdlib only.

  python3 analyze_usage.py --in ./usage [--usd-per-credit 0.00975]
  python3 analyze_usage.py --selftest
"""
import argparse
import collections
import datetime as dt
import json
import os
import statistics
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch_usage import EXPORT_FILES, ExportError, private_dir, sha256, tenant_base  # noqa: E402

# Thresholds. Tune per customer; the report prints the ones used.
MIN_REPO_SHARE = 0.01        # ignore repos under 1% of PR-review credits
DEEP_SHARE = 0.35            # flag high Deep share when Deep is >= 35% of a repo's credits
RE_REVIEW_SHARE = 0.50       # re-review loops when re-reviews are >= 50% of a repo's credits...
RE_REVIEWS_PER_PR = 2.5      # ...and PRs average >= 2.5 reviews
RE_REVIEW_CAP = 2            # savings estimate: re-reviews beyond this many per PR
LIGHT_DEEP_SHARE = 0.15      # Fast / auto-review-off candidates: Deep < 15% of credits...
LIGHT_COST_RATIO = 0.5       # ...credits per PR <= half the workspace average...
LIGHT_MIN_PRS = 30           # ...and enough PRs to matter
OUTLIER_REVIEWS = 10         # a PR with >= 10 reviews is a loop worth a look
ALREADY_FAST_SHARE = 0.8     # a repo with >= 80% Fast reviews is already on Fast
MIN_RUNWAY_DAYS = 7          # need at least this many days of recent data for a runway
PR_TYPES = ("initial", "re-review", "fix")
MODE_NAMES = {"lite": "Fast", "standard": "Balanced", "extended": "Deep", "skip": "Skip"}


class ExportProblem(Exception):
    """The export can't be analyzed as it stands; the message says why."""


def months_in(meta):
    days = (dt.date.fromisoformat(meta["end"]) - dt.date.fromisoformat(meta["start"])).days
    if days <= 0:
        raise ExportProblem(f"The export's end date ({meta['end']}) must be later than its start ({meta['start']}). "
                            f"Export again with a valid range.")
    return days / 30.44


def bucket_total(b):
    """All credits charged in one analytics bucket, every feature included."""
    if isinstance(b.get("credits"), (int, float)):
        return b["credits"]
    return sum((b.get("creditsByFeature") or {}).values())


def recent_rate(meta, recent):
    """Average daily credits (all features) over the window before the balance snapshot.

    Returns (rate, sample) or (None, reason)."""
    win = meta.get("recent_window")
    if not recent or not win:
        return None, "the export has no recent-usage window"
    lo, hi = dt.date.fromisoformat(win["start"]), dt.date.fromisoformat(win["end"])
    if recent.get("asOf"):
        hi = min(hi, dt.date.fromisoformat(recent["asOf"][:10]))
    covered = (hi - lo).days
    if covered < MIN_RUNWAY_DAYS:
        return None, f"only {max(covered, 0)} days of recent usage were available"
    used = sum(bucket_total(b) for b in recent.get("buckets", []) if lo <= dt.date.fromisoformat(b["period"][:10]) < hi)
    return used / covered, {"start": str(lo), "end": str(hi), "days": covered}


def repo_stats(rows):
    repos = collections.defaultdict(lambda: {"credits": 0.0, "reviews": 0, "prs": {}, "mode_credits": collections.Counter(),
                                             "mode_reviews": collections.Counter(), "re_credits": 0.0, "re_auto": 0, "re_reviews": 0,
                                             "auto_credits": 0.0, "auto_unknown": 0})
    for x in rows:
        r, c = repos[x["repository"]], x["credits"] or 0
        r["credits"] += c
        r["reviews"] += 1
        r["mode_credits"][x["reviewMode"]] += c
        r["mode_reviews"][x["reviewMode"]] += 1
        r["prs"].setdefault(x["prUrl"] or x["prNumber"], []).append(x)
        if x.get("auto") is True:
            r["auto_credits"] += c
        elif x.get("auto") is None:
            r["auto_unknown"] += 1
        if x["reviewType"] == "re-review":
            r["re_credits"] += c
            r["re_reviews"] += 1
            r["re_auto"] += x["auto"] is True
    return repos


def avg(credits, reviews):
    return credits / reviews if reviews else 0.0


def re_review_excess(prs):
    """Credits spent on re-reviews beyond RE_REVIEW_CAP per PR, oldest kept."""
    total = 0.0
    for runs in prs.values():
        re = sorted((x for x in runs if x["reviewType"] == "re-review"), key=lambda x: x["date"])
        total += sum(x["credits"] or 0 for x in re[RE_REVIEW_CAP:])
    return total


def share(part, whole):
    return part / whole if whole else 0.0


def per_month(credits, months):
    return None if credits is None else round(credits / months)


def analyze(meta, balance, analytics, reviews, recent=None):
    months = months_in(meta)
    rows = [x for x in reviews if x["reviewType"] in PR_TYPES and x.get("charged") is not False]
    local = [x for x in reviews if x["reviewType"] == "local"]
    repos = repo_stats(rows)
    total = sum(r["credits"] for r in repos.values())
    g_credits, g_reviews = collections.Counter(), collections.Counter()
    for r in repos.values():
        g_credits.update(r["mode_credits"]); g_reviews.update(r["mode_reviews"])
    g_avg = {m: avg(g_credits[m], g_reviews[m]) for m in g_reviews}
    n_all_prs = sum(len(r["prs"]) for r in repos.values())
    ws_cpp = total / n_all_prs if n_all_prs else 0  # workspace-wide, so many tiny repos can't drag the baseline down

    table, recs = [], []
    for name, r in repos.items():
        n_prs = len(r["prs"])
        deep = r["mode_credits"]["extended"] / r["credits"] if r["credits"] else 0
        row = {"repository": name, "credits": round(r["credits"]), "share": round(share(r["credits"], total), 4),
               "monthly_credits": round(r["credits"] / months), "prs": n_prs, "reviews": r["reviews"],
               "reviews_per_pr": round(r["reviews"] / n_prs, 2), "credits_per_pr": round(r["credits"] / n_prs),
               "deep_credit_share": round(deep, 3), "re_review_credit_share": round(r["re_credits"] / r["credits"], 3) if r["credits"] else 0,
               "re_reviews_auto_triggered": round(r["re_auto"] / r["re_reviews"], 3) if r["re_reviews"] else None,
               "mode_reviews": {MODE_NAMES.get(m, str(m)): n for m, n in r["mode_reviews"].items()}}
        table.append(row)
        if row["share"] < MIN_REPO_SHARE:
            continue
        # Price the target mode from observed runs only; with none observed the saving is unknown.
        if r["mode_reviews"]["standard"] >= 20:
            std_avg = avg(r["mode_credits"]["standard"], r["mode_reviews"]["standard"])
        else:
            std_avg = g_avg.get("standard")
        if deep >= DEEP_SHARE:
            saving = None if std_avg is None else \
                r["mode_reviews"]["extended"] * max(avg(r["mode_credits"]["extended"], r["mode_reviews"]["extended"]) - std_avg, 0)
            recs.append({"repository": name, "action": "tune_effort_selection", "monthly_credits_saved": per_month(saving, months),
                         "why": f"Deep reviews are {deep:.0%} of this repo's credits ({r['mode_reviews']['extended']} runs)."
                                + (" Scenario estimate priced from observed Balanced averages if every Deep run ran at Balanced; actual savings may be lower or higher. Refine effort-selection guidance first."
                                   if std_avg is not None else
                                   " No Balanced reviews were seen to price the scenario, so the estimated saving is unknown.")})
        if row["re_review_credit_share"] >= RE_REVIEW_SHARE and row["reviews_per_pr"] >= RE_REVIEWS_PER_PR:
            auto = row["re_reviews_auto_triggered"] or 0
            recs.append({"repository": name, "action": "cut_re_review_loops", "monthly_credits_saved": round(re_review_excess(r["prs"]) / months),
                         "auto_triggered_share": auto,
                         "why": f"Re-reviews are {row['re_review_credit_share']:.0%} of credits at {row['reviews_per_pr']} reviews per PR; "
                                f"{auto:.0%} of re-reviews were triggered automatically."})
        if deep < LIGHT_DEEP_SHARE and n_prs >= LIGHT_MIN_PRS and row["credits_per_pr"] <= LIGHT_COST_RATIO * ws_cpp:
            already_fast = share(r["mode_reviews"]["lite"], r["reviews"]) >= ALREADY_FAST_SHARE
            lite_avg = g_avg.get("lite")
            fast_delta = None if (already_fast or lite_avg is None) else r["credits"] - r["reviews"] * lite_avg
            fast_monthly = per_month(fast_delta, months)  # signed: negative means Fast would cost more
            # Only automatic runs stop when automatic review is off; unknown trigger data makes it unknown.
            off = None if r["auto_unknown"] else r["auto_credits"]
            if already_fast:
                fast_note = "It already runs mostly in Fast mode."
            elif fast_delta is None:
                fast_note = "No Fast reviews were seen to price a switch, so that saving is unknown."
            elif fast_delta <= 0:
                fast_note = f"Fast mode would likely cost more (about {-fast_monthly:,} credits a month)."
            else:
                fast_note = ""
            recs.append({"repository": name, "action": "fast_or_auto_review_off",
                         "monthly_credits_saved": fast_monthly if fast_monthly and fast_monthly > 0 else None,
                         "fast_mode_monthly_credit_change": None if fast_monthly is None else -fast_monthly,
                         "already_fast": already_fast,
                         "monthly_credits_if_off": per_month(off, months),
                         "why": f"{n_prs} PRs at {row['credits_per_pr']} credits each (workspace average {ws_cpp:.0f}) with little Deep review: "
                                f"likely config or automation changes. {fast_note}".rstrip()})
    table.sort(key=lambda r: -r["credits"])
    recs.sort(key=lambda r: (r["monthly_credits_saved"] is None, -(r["monthly_credits_saved"] or 0)))

    prs = [(url, runs) for r in repos.values() for url, runs in r["prs"].items()]
    counts = [len(runs) for _, runs in prs]
    outliers = sorted(({"pr": url, "reviews": len(runs), "credits": round(sum(x["credits"] or 0 for x in runs))}
                       for url, runs in prs if len(runs) >= OUTLIER_REVIEWS), key=lambda p: -p["credits"])

    rate, sample = recent_rate(meta, recent)
    remaining = (balance.get("credits") or {}).get("current")
    if remaining is None:
        days_left = None
    elif remaining <= 0:
        days_left = 0
    elif rate:
        days_left = round(remaining / rate, 1)
    else:
        days_left = None
    weekly = collections.OrderedDict()
    for b in analytics["buckets"]:
        d = dt.date.fromisoformat(b["period"][:10])
        wk = str(d - dt.timedelta(days=d.weekday()))
        weekly[wk] = weekly.get(wk, 0) + b["creditsByFeature"].get("pr_review", 0)
    # Attribution is computed here; person records stay out of insights.json.
    persons = [p for p in analytics["totals"].get("byPerson", []) if p.get("kind") != "none"]

    return {
        "period": {k: meta[k] for k in ("start", "end")}, "as_of": meta.get("as_of"),
        "totals": {"pr_review_credits": round(total), "monthly_pr_review_credits": round(total / months), "prs": len(prs),
                   "reviews": len(rows), "avg_reviews_per_pr": round(statistics.mean(counts), 2) if counts else 0,
                   "median_reviews_per_pr": statistics.median(counts) if counts else 0,
                   "local_review_credits": round(sum(x["credits"] or 0 for x in local)),
                   "local_review_credits_charged": round(sum(x["credits"] or 0 for x in local if x.get("charged")))},
        "runway": {"pool": (balance.get("credits") or {}).get("maximum"), "remaining": remaining, "cycle_end": balance.get("cycleEnd"),
                   "rate_basis": "all credit use in the pool",
                   "recent_avg_daily_credits": None if rate is None else round(rate),
                   "recent_sample": sample if rate is not None else None,
                   "runway_unavailable_reason": sample if rate is None else
                   (f"no credits were used from {sample['start']} to {sample['end']}" if not rate else None),
                   "days_left_at_recent_rate": days_left},
        "credits_by_mode": {MODE_NAMES.get(m, str(m)): {"credits": round(g_credits[m]), "reviews": g_reviews[m], "avg": round(g_avg[m])} for m in g_reviews},
        "weekly_pr_review_credits": {k: round(v) for k, v in weekly.items()},
        "recommendations": recs,
        "repositories": table,
        "outlier_prs": outliers[:25], "outlier_pr_count": len(outliers),
        "outlier_pr_credit_share": round(share(sum(p["credits"] for p in outliers), total), 3),
        "person_attribution_share": round(share(sum(p["credits"] for p in persons), analytics["totals"]["credits"]), 3),
        "thresholds": {k: v for k, v in globals().items() if k.isupper() and isinstance(v, (int, float))},
    }


ACTION_TEXT = {
    "tune_effort_selection": "Tune Deep effort selection",
    "cut_re_review_loops": "Cut re-review loops",
    "fast_or_auto_review_off": "Fast mode, or automatic review off",
}


def report(ins, usd):
    money = (lambda c: f"{c:,.0f} credits (${c * usd:,.0f})") if usd else (lambda c: f"{c:,.0f} credits")
    t, rw = ins["totals"], ins["runway"]
    out = [f"# Qodo credit usage, {ins['period']['start']} to {ins['period']['end']}", "",
           f"- PR reviews: {money(t['pr_review_credits'])} over {t['prs']:,} PRs and {t['reviews']:,} reviews; about {money(t['monthly_pr_review_credits'])} a month.",
           f"- Reviews per PR: average {t['avg_reviews_per_pr']}, median {t['median_reviews_per_pr']}. "
           f"{ins['outlier_pr_count']} PRs had {OUTLIER_REVIEWS}+ reviews and took {ins['outlier_pr_credit_share']:.0%} of credits."]
    if rw["remaining"] is not None:
        pool = f" of {rw['pool']:,.0f}" if rw["pool"] is not None else ""
        line = f"- Balance: {rw['remaining']:,.0f}{pool} credits left"
        days = rw["days_left_at_recent_rate"]
        if days == 0:
            line += ". **The credit pool is used up.**"
        elif days is not None:
            smp = rw["recent_sample"]
            when = "less than a day" if days < 1 else f"about {days:,.0f} days"
            line += (f"; at the rate of all credit use from {smp['start']} to {smp['end']} "
                     f"({rw['recent_avg_daily_credits']:,}/day) that lasts {when}.")
        else:
            line += f"; no runway estimate, because {rw['runway_unavailable_reason']}."
        out.append(line)
    if t["local_review_credits"]:
        out.append(f"- Local (pre-PR) reviews: {money(t['local_review_credits'])} metered, {money(t['local_review_credits_charged'])} charged.")
    out += ["", "## Recommendations", "",
            "Savings are estimates from this period's data, per month. They overlap, so don't add them up.", "",
            "| Repository | Action | Saves / month | Why |", "|---|---|---|---|"]
    for r in ins["recommendations"]:
        extra = ""
        if "monthly_credits_if_off" in r:
            if r["monthly_credits_if_off"] is None:
                extra = " The saving from turning automatic review off is unknown: some runs don't say how they were triggered."
            else:
                extra = (f" Turning automatic review off saves at most {money(r['monthly_credits_if_off'])} "
                         f"(its automatic runs), less any reviews people then request by hand.")
        saved = "unknown" if r["monthly_credits_saved"] is None else money(r["monthly_credits_saved"])
        if r["action"] == "tune_effort_selection" and r["monthly_credits_saved"] is not None:
            saved += " (Balanced-ceiling scenario)"
        out.append(f"| {r['repository']} | {ACTION_TEXT[r['action']]} | {saved} | {r['why']}{extra} |")
    out += ["", "## Repositories by spend", "",
            "| Repository | Share | Credits / month | PRs | Reviews / PR | Credits / PR | Deep share | Re-review share |", "|---|---|---|---|---|---|---|---|"]
    for r in ins["repositories"][:20]:
        out.append(f"| {r['repository']} | {r['share']:.1%} | {r['monthly_credits']:,} | {r['prs']} | {r['reviews_per_pr']} | "
                   f"{r['credits_per_pr']} | {r['deep_credit_share']:.0%} | {r['re_review_credit_share']:.0%} |")
    out += ["", "## Review depth", "", "| Mode | Reviews | Credits | Avg credits |", "|---|---|---|---|"]
    out += [f"| {m} | {v['reviews']:,} | {v['credits']:,} | {v['avg']} |" for m, v in ins["credits_by_mode"].items()]
    out += ["", f"## PRs with {OUTLIER_REVIEWS}+ reviews (top 10)", "", "| PR | Reviews | Credits |", "|---|---|---|"]
    out += [f"| {p['pr']} | {p['reviews']} | {p['credits']:,} |" for p in ins["outlier_prs"][:10]]
    out += ["", "## Weekly PR-review credits", "", "| Week of | Credits |", "|---|---|"]
    out += [f"| {k} | {v:,} |" for k, v in ins["weekly_pr_review_credits"].items()]
    out += ["", "## Limits of this data", "",
            f"- Only {ins['person_attribution_share']:.0%} of credits are tied to a person, so this can't split agent PRs from human PRs.",
            "- Review value (findings accepted) is not in the billing data; confirm a repo's reviews aren't relied on before turning them off.",
            "- First and last weeks are partial."]
    return "\n".join(out) + "\n"


def load_export(src):
    """Read an export, refusing one whose files don't match the hashes in its meta.json."""
    meta_path = src / "meta.json"
    if not meta_path.exists():
        raise ExportProblem(f"No meta.json in {src}: the export is missing or didn't finish. Run fetch_usage.py again.")
    meta = json.loads(meta_path.read_text())
    files = meta.get("files") or {}
    missing = [n for n in EXPORT_FILES if n not in files]
    if missing:
        raise ExportProblem(f"{src}/meta.json doesn't list {', '.join(missing)}; export again with this version of fetch_usage.py.")
    for name, digest in files.items():
        if not (src / name).exists() or sha256(src / name) != digest:
            raise ExportProblem(f"{src}/{name} doesn't match this export's meta.json (an interrupted or mixed export). "
                                f"Run fetch_usage.py again.")
    load = lambda n: json.loads((src / n).read_text())
    return meta, load("balance.json"), load("analytics.json"), load("reviews.json"), load("recent.json")


def write_output(path, text):
    """Replace path with an owner-only file."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")  # mkstemp creates 0600
    try:
        with os.fdopen(fd, "w") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def selftest():
    def run(repo, pr, typ, mode, credits, day, auto=True):
        return {"repository": repo, "prUrl": f"{repo}/{pr}", "prNumber": pr, "reviewType": typ, "reviewMode": mode,
                "credits": credits, "date": f"2026-11-{day:02d}T00:00:00Z", "auto": auto, "charged": True}

    def raises(fn, text):
        try:
            fn()
        except ExportProblem as e:
            assert text in str(e), str(e)
            return
        raise AssertionError(f"expected ExportProblem containing {text!r}")

    reviews = []
    for pr in range(40):  # heavy repo: deep + long re-review loops
        reviews += [run("o/heavy", pr, "initial", "extended", 500, 1)] + [run("o/heavy", pr, "re-review", "standard", 100, d) for d in range(2, 8)]
        reviews += [run("o/heavy", 100 + pr, "initial", "standard", 100, 1)]
    for pr in range(60):  # config repo: many cheap PRs, already on Fast, a third requested by hand
        reviews += [run("o/config", pr, "initial", "lite", 20, 3, auto=pr % 3 != 0)]
    reviews += [run("o/mid", pr, "initial", "standard", 250, 4) for pr in range(30)]
    reviews += [{"repository": None, "prUrl": None, "prNumber": None, "reviewType": "local", "reviewMode": "standard",
                 "credits": 50, "date": "2026-11-05T00:00:00Z", "auto": None, "charged": False}]
    meta = {"start": "2026-11-01", "end": "2026-12-01", "as_of": "2026-12-01T00:00:00Z",
            "recent_window": {"start": "2026-11-17", "end": "2026-12-01"}}
    buckets = [{"period": f"2026-11-{d:02d}T00:00:00Z", "creditsByFeature": {"pr_review": 1000}} for d in range(1, 31)]
    analytics = {"buckets": buckets, "asOf": meta["as_of"],
                 "totals": {"credits": 50000, "byPerson": [{"label": "a@b.c", "kind": "user", "credits": 5000}]}}
    # Runway counts every feature that draws on the pool, not only PR reviews.
    recent = {"buckets": [{"period": f"2026-11-{d:02d}T00:00:00Z", "creditsByFeature": {"pr_review": 600, "chat": 400}}
                          for d in range(17, 31)], "asOf": meta["as_of"]}
    balance = {"credits": {"current": 30000, "maximum": 100000}}
    ins = analyze(meta, balance, analytics, reviews, recent)
    acts = {(r["repository"], r["action"]) for r in ins["recommendations"]}
    assert ("o/heavy", "tune_effort_selection") in acts, acts
    assert ("o/heavy", "cut_re_review_loops") in acts, acts
    assert ("o/config", "fast_or_auto_review_off") in acts, acts
    assert not any(r == "o/mid" for r, _ in acts), acts
    heavy = next(r for r in ins["recommendations"] if r["action"] == "cut_re_review_loops")
    assert heavy["monthly_credits_saved"] == round(40 * 4 * 100 / months_in(meta)), heavy  # 4 of 6 re-reviews past the cap
    cfg = next(r for r in ins["recommendations"] if r["repository"] == "o/config")
    assert cfg["already_fast"] and cfg["monthly_credits_saved"] is None, cfg  # already Fast: no Fast saving claimed
    assert cfg["monthly_credits_if_off"] == round(40 * 20 / months_in(meta)), cfg  # automatic runs only
    assert ins["runway"]["days_left_at_recent_rate"] == 30 and ins["runway"]["recent_avg_daily_credits"] == 1000, ins["runway"]
    assert ins["totals"]["local_review_credits"] == 50
    assert "persons" not in ins and "a@b.c" not in json.dumps(ins) and ins["person_attribution_share"] == 0.1
    text = report(ins, 0.01)
    assert "Tune Deep effort selection" in text and "Balanced-ceiling scenario" in text and "unknown" in text and "less any reviews people then request" in text
    # Unknown savings sort last.
    assert ins["recommendations"][-1]["monthly_credits_saved"] is None

    # Equal or reversed dates are refused instead of dividing by zero.
    raises(lambda: analyze({**meta, "end": meta["start"]}, balance, analytics, reviews, recent), "later than")
    raises(lambda: analyze({**meta, "end": "2026-10-01"}, balance, analytics, reviews, recent), "later than")

    # No charged reviews: spend is zero, not an invented 1 credit.
    empty = analyze(meta, balance, {**analytics, "totals": {"credits": 0, "byPerson": []}}, [], recent)
    assert empty["totals"]["pr_review_credits"] == 0 and empty["totals"]["monthly_pr_review_credits"] == 0, empty["totals"]
    free = analyze(meta, balance, analytics, [run("o/free", pr, "initial", "standard", 0, 2) for pr in range(5)], recent)
    assert free["totals"]["pr_review_credits"] == 0 and free["repositories"][0]["share"] == 0
    report(empty, None)

    # Exhausted pool and under a day left are shown, not hidden.
    gone = analyze(meta, {"credits": {"current": 0, "maximum": 100000}}, analytics, reviews, recent)
    assert gone["runway"]["days_left_at_recent_rate"] == 0 and "used up" in report(gone, None)
    low = analyze(meta, {"credits": {"current": 300, "maximum": 100000}}, analytics, reviews, recent)
    assert "less than a day" in report(low, None)
    # No recent window: no runway, but the balance still shows.
    idle = analyze(meta, balance, analytics, reviews, {"buckets": [], "asOf": meta["as_of"]})
    assert idle["runway"]["days_left_at_recent_rate"] is None and "no credits were used" in report(idle, None)
    norecent = analyze({k: v for k, v in meta.items() if k != "recent_window"}, balance, analytics, reviews, None)
    assert norecent["runway"]["days_left_at_recent_rate"] is None and "30,000 of 100,000 credits left" in report(norecent, None)
    short = analyze({**meta, "recent_window": {"start": "2026-11-28", "end": "2026-12-01"}}, balance, analytics, reviews, recent)
    assert short["runway"]["days_left_at_recent_rate"] is None and "only 3 days" in short["runway"]["runway_unavailable_reason"]

    # Target modes never seen: the saving is unknown, not the whole spend.
    unseen = [run("o/deep", pr, "initial", "extended", 400, 2) for pr in range(30)]
    unseen += [run("o/bots", pr, "initial", "extended" if pr < 3 else "lite", 10, 2) for pr in range(40)]
    u = analyze(meta, balance, analytics, unseen, recent)
    cap = next(r for r in u["recommendations"] if r["action"] == "tune_effort_selection")
    assert cap["monthly_credits_saved"] is None, cap
    # Fast that would cost more shows the increase and isn't ranked as a saving.
    pricey = [run("o/cheap", pr, "initial", "standard", 10, 2) for pr in range(40)]
    pricey += [run("o/big", pr, "initial", "lite", 30, 2) for pr in range(30)] + [run("o/big", 100 + pr, "initial", "standard", 600, 2) for pr in range(30)]
    pr_ins = analyze(meta, balance, analytics, pricey, recent)
    cheap = next(r for r in pr_ins["recommendations"] if r["repository"] == "o/cheap")
    assert cheap["monthly_credits_saved"] is None and cheap["fast_mode_monthly_credit_change"] > 0, cheap
    assert "cost more" in cheap["why"]
    # Unknown trigger data makes the auto-off saving unknown.
    unk = analyze(meta, balance, analytics, [run("o/u", pr, "initial", "lite", 5, 2, auto=None) for pr in range(40)]
                  + [run("o/v", pr, "initial", "standard", 300, 2) for pr in range(40)], recent)
    assert next(r for r in unk["recommendations"] if r["repository"] == "o/u")["monthly_credits_if_off"] is None

    assert tenant_base("https://app.acme.st.qodo.ai/home") == "https://qodo-platform.acme.st.qodo.ai"
    assert tenant_base("https://app.qodo.ai/signin") is None

    # An export is only analyzed when every file matches its meta.json; outputs are owner-only.
    import fetch_usage
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "usage"
        files = {"balance.json": json.dumps(balance), "analytics.json": json.dumps(analytics), "recent.json": json.dumps(recent),
                 "reviews.json": json.dumps(reviews), "reviews.csv": "date\n"}
        fetch_usage.write_export(src, {k: v for k, v in meta.items()}, files)
        m, *_ = load_export(src)
        write_output(src / "report.md", "x")
        if os.name == "posix":
            assert (src / "report.md").stat().st_mode & 0o077 == 0
        (src / "reviews.json").write_text("[]")  # a file from another run
        raises(lambda: load_export(src), "doesn't match")
    print("ok")


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--in", dest="src", default="qodo-usage")
    p.add_argument("--usd-per-credit", type=float, default=None, help="contract price, to show dollars")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    src = Path(a.src)
    try:
        meta, balance, analytics, reviews, recent = load_export(src)
        ins = analyze(meta, balance, analytics, reviews, recent)
        private_dir(src)
    except (ExportProblem, ExportError) as e:
        sys.exit(str(e))
    write_output(src / "insights.json", json.dumps(ins, indent=1))
    write_output(src / "report.md", report(ins, a.usd_per_credit))
    print(f"{len(ins['recommendations'])} recommendations -> {src}/report.md, {src}/insights.json")


if __name__ == "__main__":
    sys.exit(main())
