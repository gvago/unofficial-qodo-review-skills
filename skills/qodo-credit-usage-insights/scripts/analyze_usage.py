#!/usr/bin/env python3
"""Turn a fetch_usage.py export into ranked, per-repo cost recommendations.

Reads meta.json, balance.json, analytics.json and reviews.json from --in, writes
insights.json and report.md next to them. Stdlib only.

  python3 analyze_usage.py --in ./usage [--usd-per-credit 0.00975]
  python3 analyze_usage.py --selftest
"""
import argparse
import collections
import datetime as dt
import json
import statistics
import sys
from pathlib import Path

# Thresholds. Tune per customer; the report prints the ones used.
MIN_REPO_SHARE = 0.01        # ignore repos under 1% of PR-review credits
DEEP_SHARE = 0.35            # cap at Balanced when Deep is >= 35% of a repo's credits
RE_REVIEW_SHARE = 0.50       # re-review loops when re-reviews are >= 50% of a repo's credits...
RE_REVIEWS_PER_PR = 2.5      # ...and PRs average >= 2.5 reviews
RE_REVIEW_CAP = 2            # savings estimate: re-reviews beyond this many per PR
LIGHT_DEEP_SHARE = 0.15      # Fast / auto-review-off candidates: Deep < 15% of credits...
LIGHT_COST_RATIO = 0.5       # ...credits per PR <= half the workspace average...
LIGHT_MIN_PRS = 30           # ...and enough PRs to matter
OUTLIER_REVIEWS = 10         # a PR with >= 10 reviews is a loop worth a look
PR_TYPES = ("initial", "re-review", "fix")
MODE_NAMES = {"lite": "Fast", "standard": "Balanced", "extended": "Deep", "skip": "Skip"}


def months_in(meta):
    return (dt.date.fromisoformat(meta["end"]) - dt.date.fromisoformat(meta["start"])).days / 30.44


def repo_stats(rows):
    repos = collections.defaultdict(lambda: {"credits": 0.0, "reviews": 0, "prs": {}, "mode_credits": collections.Counter(),
                                             "mode_reviews": collections.Counter(), "re_credits": 0.0, "re_auto": 0, "re_reviews": 0})
    for x in rows:
        r, c = repos[x["repository"]], x["credits"] or 0
        r["credits"] += c
        r["reviews"] += 1
        r["mode_credits"][x["reviewMode"]] += c
        r["mode_reviews"][x["reviewMode"]] += 1
        r["prs"].setdefault(x["prUrl"] or x["prNumber"], []).append(x)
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


def analyze(meta, balance, analytics, reviews):
    months = months_in(meta)
    rows = [x for x in reviews if x["reviewType"] in PR_TYPES and x.get("charged") is not False]
    local = [x for x in reviews if x["reviewType"] == "local"]
    repos = repo_stats(rows)
    total = sum(r["credits"] for r in repos.values()) or 1.0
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
        row = {"repository": name, "credits": round(r["credits"]), "share": round(r["credits"] / total, 4),
               "monthly_credits": round(r["credits"] / months), "prs": n_prs, "reviews": r["reviews"],
               "reviews_per_pr": round(r["reviews"] / n_prs, 2), "credits_per_pr": round(r["credits"] / n_prs),
               "deep_credit_share": round(deep, 3), "re_review_credit_share": round(r["re_credits"] / r["credits"], 3) if r["credits"] else 0,
               "re_reviews_auto_triggered": round(r["re_auto"] / r["re_reviews"], 3) if r["re_reviews"] else None,
               "mode_reviews": {MODE_NAMES.get(m, str(m)): n for m, n in r["mode_reviews"].items()}}
        table.append(row)
        if row["share"] < MIN_REPO_SHARE:
            continue
        std_avg = avg(r["mode_credits"]["standard"], r["mode_reviews"]["standard"]) if r["mode_reviews"]["standard"] >= 20 else g_avg.get("standard", 0)
        if deep >= DEEP_SHARE:
            saving = r["mode_reviews"]["extended"] * max(avg(r["mode_credits"]["extended"], r["mode_reviews"]["extended"]) - std_avg, 0)
            recs.append({"repository": name, "action": "cap_depth_at_balanced", "monthly_credits_saved": round(saving / months),
                         "why": f"Deep reviews are {deep:.0%} of this repo's credits ({r['mode_reviews']['extended']} runs)."})
        if row["re_review_credit_share"] >= RE_REVIEW_SHARE and row["reviews_per_pr"] >= RE_REVIEWS_PER_PR:
            auto = row["re_reviews_auto_triggered"] or 0
            recs.append({"repository": name, "action": "cut_re_review_loops", "monthly_credits_saved": round(re_review_excess(r["prs"]) / months),
                         "auto_triggered_share": auto,
                         "why": f"Re-reviews are {row['re_review_credit_share']:.0%} of credits at {row['reviews_per_pr']} reviews per PR; "
                                f"{auto:.0%} of re-reviews were triggered automatically."})
        if deep < LIGHT_DEEP_SHARE and n_prs >= LIGHT_MIN_PRS and row["credits_per_pr"] <= LIGHT_COST_RATIO * ws_cpp:
            fast = r["credits"] - r["reviews"] * g_avg.get("lite", 0)
            recs.append({"repository": name, "action": "fast_or_auto_review_off", "monthly_credits_saved": round(max(fast, 0) / months),
                         "monthly_credits_if_off": row["monthly_credits"],
                         "why": f"{n_prs} PRs at {row['credits_per_pr']} credits each (workspace average {ws_cpp:.0f}) with little Deep review: "
                                f"likely config or automation changes."})
    table.sort(key=lambda r: -r["credits"])
    recs.sort(key=lambda r: -r["monthly_credits_saved"])

    prs = [(url, runs) for r in repos.values() for url, runs in r["prs"].items()]
    counts = [len(runs) for _, runs in prs]
    outliers = sorted(({"pr": url, "reviews": len(runs), "credits": round(sum(x["credits"] or 0 for x in runs))}
                       for url, runs in prs if len(runs) >= OUTLIER_REVIEWS), key=lambda p: -p["credits"])

    days = [b for b in analytics["buckets"] if b["period"][:10] < (analytics.get("asOf") or "9999")[:10]][-14:]
    recent = sum(b["creditsByFeature"].get("pr_review", 0) for b in days) / len(days) if days else 0
    remaining = (balance.get("credits") or {}).get("current")
    weekly = collections.OrderedDict()
    for b in analytics["buckets"]:
        d = dt.date.fromisoformat(b["period"][:10])
        wk = str(d - dt.timedelta(days=d.weekday()))
        weekly[wk] = weekly.get(wk, 0) + b["creditsByFeature"].get("pr_review", 0)
    persons = [p for p in analytics["totals"].get("byPerson", []) if p.get("kind") != "none"]

    return {
        "period": {k: meta[k] for k in ("start", "end")}, "as_of": meta.get("as_of"),
        "totals": {"pr_review_credits": round(total), "monthly_pr_review_credits": round(total / months), "prs": len(prs),
                   "reviews": len(rows), "avg_reviews_per_pr": round(statistics.mean(counts), 2) if counts else 0,
                   "median_reviews_per_pr": statistics.median(counts) if counts else 0,
                   "local_review_credits": round(sum(x["credits"] or 0 for x in local)),
                   "local_review_credits_charged": round(sum(x["credits"] or 0 for x in local if x.get("charged")))},
        "runway": {"pool": (balance.get("credits") or {}).get("maximum"), "remaining": remaining, "cycle_end": balance.get("cycleEnd"),
                   "last_14_day_avg_daily_credits": round(recent),
                   "days_left_at_recent_rate": round(remaining / recent) if remaining and recent else None},
        "credits_by_mode": {MODE_NAMES.get(m, str(m)): {"credits": round(g_credits[m]), "reviews": g_reviews[m], "avg": round(g_avg[m])} for m in g_reviews},
        "weekly_pr_review_credits": {k: round(v) for k, v in weekly.items()},
        "recommendations": recs,
        "repositories": table,
        "outlier_prs": outliers[:25], "outlier_pr_count": len(outliers),
        "outlier_pr_credit_share": round(sum(p["credits"] for p in outliers) / total, 3),
        "person_attribution_share": round(sum(p["credits"] for p in persons) / (analytics["totals"]["credits"] or 1), 3),
        "persons": persons,
        "thresholds": {k: v for k, v in globals().items() if k.isupper() and isinstance(v, (int, float))},
    }


ACTION_TEXT = {
    "cap_depth_at_balanced": "Cap review depth at Balanced",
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
    if rw["days_left_at_recent_rate"]:
        out.append(f"- Balance: {rw['remaining']:,.0f} of {rw['pool']:,.0f} credits left; at the last 14 days' rate "
                   f"({rw['last_14_day_avg_daily_credits']:,}/day) that lasts about {rw['days_left_at_recent_rate']} days.")
    if t["local_review_credits"]:
        out.append(f"- Local (pre-PR) reviews: {money(t['local_review_credits'])} metered, {money(t['local_review_credits_charged'])} charged.")
    out += ["", "## Recommendations", "",
            "Savings are estimates from this period's data, per month. They overlap, so don't add them up.", "",
            "| Repository | Action | Saves / month | Why |", "|---|---|---|---|"]
    for r in ins["recommendations"]:
        extra = f" Turning automatic review off saves {money(r['monthly_credits_if_off'])}." if "monthly_credits_if_off" in r else ""
        out.append(f"| {r['repository']} | {ACTION_TEXT[r['action']]} | {money(r['monthly_credits_saved'])} | {r['why']}{extra} |")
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


def selftest():
    def run(repo, pr, typ, mode, credits, day, auto=True):
        return {"repository": repo, "prUrl": f"{repo}/{pr}", "prNumber": pr, "reviewType": typ, "reviewMode": mode,
                "credits": credits, "date": f"2026-11-{day:02d}T00:00:00Z", "auto": auto, "charged": True}
    reviews = []
    for pr in range(40):  # heavy repo: deep + long re-review loops
        reviews += [run("o/heavy", pr, "initial", "extended", 500, 1)] + [run("o/heavy", pr, "re-review", "standard", 100, d) for d in range(2, 8)]
        reviews += [run("o/heavy", 100 + pr, "initial", "standard", 100, 1)]
    for pr in range(60):  # config repo: many cheap PRs
        reviews += [run("o/config", pr, "initial", "lite", 20, 3)]
    reviews += [run("o/mid", pr, "initial", "standard", 250, 4) for pr in range(30)]
    reviews += [{"repository": None, "prUrl": None, "prNumber": None, "reviewType": "local", "reviewMode": "standard",
                 "credits": 50, "date": "2026-11-05T00:00:00Z", "auto": None, "charged": False}]
    meta = {"start": "2026-11-01", "end": "2026-12-01", "as_of": "2026-12-01T00:00:00Z"}
    buckets = [{"period": f"2026-11-{d:02d}T00:00:00Z", "creditsByFeature": {"pr_review": 1000}} for d in range(1, 31)]
    analytics = {"buckets": buckets, "asOf": meta["as_of"], "totals": {"credits": 50000, "byPerson": []}}
    ins = analyze(meta, {"credits": {"current": 30000, "maximum": 100000}}, analytics, reviews)
    acts = {(r["repository"], r["action"]) for r in ins["recommendations"]}
    assert ("o/heavy", "cap_depth_at_balanced") in acts, acts
    assert ("o/heavy", "cut_re_review_loops") in acts, acts
    assert ("o/config", "fast_or_auto_review_off") in acts, acts
    assert not any(r == "o/mid" for r, _ in acts), acts
    heavy = next(r for r in ins["recommendations"] if r["action"] == "cut_re_review_loops")
    assert heavy["monthly_credits_saved"] == round(40 * 4 * 100 / months_in(meta)), heavy  # 4 of 6 re-reviews past the cap
    assert ins["runway"]["days_left_at_recent_rate"] == 30 and ins["totals"]["local_review_credits"] == 50
    assert "Cap review depth" in report(ins, 0.01)
    sys.path.insert(0, str(Path(__file__).parent))
    from fetch_usage import tenant_base
    assert tenant_base("https://app.acme.st.qodo.ai/home") == "https://qodo-platform.acme.st.qodo.ai"
    assert tenant_base("https://app.qodo.ai/signin") is None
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
    load = lambda n: json.loads((src / f"{n}.json").read_text())
    ins = analyze(load("meta"), load("balance"), load("analytics"), load("reviews"))
    (src / "insights.json").write_text(json.dumps(ins, indent=1))
    (src / "report.md").write_text(report(ins, a.usd_per_credit))
    print(f"{len(ins['recommendations'])} recommendations -> {src}/report.md, {src}/insights.json")


if __name__ == "__main__":
    sys.exit(main())
