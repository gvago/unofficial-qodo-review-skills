#!/usr/bin/env python3
"""Export a Qodo workspace's credit usage through the portal's billing metering API.

Writes into --out: meta.json, balance.json, analytics.json (daily buckets and range
totals), reviews.json (one row per review run) and reviews.csv (the same rows, flat).

Needs the billing owner's Qodo API key in QODO_API_KEY. QODO_API_BASE is optional:
a key used against the wrong host gets a redirect to its own tenant, which is followed.
Stdlib only.

  QODO_API_KEY=sk-... python3 fetch_usage.py --start 2026-10-01 --end 2026-12-16 --out ./usage
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://qodo-platform.qodo.ai"
CSV_COLUMNS = ["date", "repository", "prNumber", "prUrl", "reviewType", "reviewMode",
               "auto", "credits", "charged", "person", "personKind", "requestId"]


def tenant_base(redirect_to):
    """https://app.acme.st.qodo.ai/... -> https://qodo-platform.acme.st.qodo.ai (None when it is a sign-in page)."""
    host = urllib.parse.urlparse(redirect_to).hostname or ""
    if not host.startswith("app.") or host == "app.qodo.ai":
        return None
    return "https://qodo-platform." + host[len("app."):]


class Client:
    def __init__(self, base, key):
        self.base, self.key = base.rstrip("/"), key

    def get(self, path, params=None):
        url = f"{self.base}/billing/v1/{path}" + (f"?{urllib.parse.urlencode(params, doseq=True)}" if params else "")
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.key}"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")
            if e.code == 409:
                target = tenant_base(json.loads(body).get("detail", {}).get("redirectTo", ""))
                if target and target != self.base:
                    print(f"key belongs to {target}; switching host", file=sys.stderr)
                    self.base = target
                    return self.get(path, params)
                sys.exit("The API key was not accepted for any tenant. Create a fresh key in the Qodo portal.")
            if e.code in (401, 403):
                sys.exit(f"HTTP {e.code}: usage breakdown needs the account's billing owner (or org owner for "
                         f"the per-person split). Server said: {body[:200]}")
            raise


def review_row(item):
    person = item.get("person") or {}
    row = {c: item.get(c) for c in CSV_COLUMNS}
    row["person"], row["personKind"] = person.get("label"), person.get("kind")
    return row


def fetch_reviews(client, start, end):
    # The server stops one query at ~10,100 rows (isTruncated), so page through weekly windows.
    rows, day = [], start
    while day < end:
        nxt, cursor = min(day + dt.timedelta(days=7), end), None
        win = {"start_date": f"{day}T00:00:00Z", "end_date": f"{nxt}T00:00:00Z", "limit": 100}
        while True:
            page = client.get("metering/breakdown/reviews", {**win, **({"cursor": cursor} if cursor else {})})
            rows += page["reviews"]
            if page.get("isTruncated"):
                print(f"warning: week of {day} was truncated by the server", file=sys.stderr)
            cursor = page.get("nextCursor")
            if not page.get("hasMore") or not cursor:
                break
        day = nxt
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--start", required=True, help="YYYY-MM-DD, inclusive (UTC)")
    p.add_argument("--end", required=True, help="YYYY-MM-DD, exclusive (UTC)")
    p.add_argument("--out", default="qodo-usage")
    a = p.parse_args()
    start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
    if (end - start).days > 366:
        sys.exit("Daily buckets cover at most 366 days; split the range.")
    if "QODO_API_KEY" not in os.environ:
        sys.exit("Set QODO_API_KEY to the billing owner's Qodo API key.")

    client = Client(os.environ.get("QODO_API_BASE", DEFAULT_BASE), os.environ["QODO_API_KEY"])
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = {"start_date": f"{start}T00:00:00Z", "end_date": f"{end}T00:00:00Z"}

    balance = client.get("quota/balance")
    analytics = client.get("metering/breakdown/analytics",
                           {**rng, "metric": "credits", "granularity": "day", "include": "person"})
    reviews = fetch_reviews(client, start, end)

    meta = {"start": str(start), "end": str(end), "api_base": client.base, "as_of": analytics.get("asOf")}
    for name, data in (("meta", meta), ("balance", balance), ("analytics", analytics), ("reviews", reviews)):
        (out / f"{name}.json").write_text(json.dumps(data, indent=1))
    with open(out / "reviews.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        w.writeheader()
        w.writerows(review_row(r) for r in reviews)
    print(f"{len(reviews)} review runs, {analytics['totals']['credits']:.0f} credits -> {out}/")


if __name__ == "__main__":
    main()
