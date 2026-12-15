#!/usr/bin/env python3
"""Export a Qodo workspace's credit usage through the portal's billing metering API.

Writes into --out: meta.json, balance.json, analytics.json (daily buckets and range
totals for the period), recent.json (daily buckets for the 14 days before the balance
snapshot), reviews.json (one row per review run) and reviews.csv (the same rows, flat).
meta.json is written last and lists a SHA-256 for every other file, so a run that was
interrupted halfway can't be analyzed as if it were complete. Files are owner-only.

Needs the billing owner's Qodo API key in QODO_API_KEY, set beforehand through a secret
manager or a protected environment, never typed into the command line. QODO_API_BASE is
optional and must be an https host under qodo.ai (for a single-tenant deployment,
https://qodo-platform.<tenant>.st.qodo.ai). The key is only ever sent to that host:
redirects are not followed, and a key that belongs to another tenant stops the run with
the host to configure. Stdlib only.

  python3 fetch_usage.py --start 2026-10-01 --end 2026-12-16 --out ./usage
  python3 fetch_usage.py --selftest
"""
import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import os
import shutil
import stat
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

DEFAULT_BASE = "https://qodo-platform.qodo.ai"
ALLOWED_DOMAIN = "qodo.ai"
CSV_COLUMNS = ["date", "repository", "prNumber", "prUrl", "reviewType", "reviewMode",
               "auto", "credits", "charged", "person", "personKind", "requestId"]
RECENT_DAYS = 14
MIN_WINDOW = dt.timedelta(hours=1)  # smallest window a truncated query is split into
EXPORT_FILES = ("balance.json", "analytics.json", "recent.json", "reviews.json", "reviews.csv")


class ExportError(Exception):
    """The export can't be completed; the message says what to do."""


def is_allowed_host(host):
    host = (host or "").lower().rstrip(".")
    return host == ALLOWED_DOMAIN or host.endswith("." + ALLOWED_DOMAIN)


def validate_base(base):
    """Return the normalized API base, or raise when the key must not be sent there."""
    u = urllib.parse.urlparse(base.strip())
    try:
        port = u.port
    except ValueError:
        port = -1
    if u.scheme != "https" or not is_allowed_host(u.hostname) or u.username or u.password or port not in (None, 443):
        raise ExportError(f"QODO_API_BASE must be an https host under {ALLOWED_DOMAIN}, "
                          f"for example https://qodo-platform.<tenant>.st.qodo.ai. Got: {base!r}")
    if u.path not in ("", "/") or u.query or u.fragment:
        raise ExportError(f"QODO_API_BASE must be a bare host with no path or query. Got: {base!r}")
    return f"https://{u.hostname.lower().rstrip('.')}"


def tenant_base(redirect_to):
    """https://app.acme.st.qodo.ai/... -> https://qodo-platform.acme.st.qodo.ai.

    None for the shared sign-in host or anything outside qodo.ai."""
    u = urllib.parse.urlparse(redirect_to or "")
    host = (u.hostname or "").lower().rstrip(".")
    if u.scheme != "https" or not host.startswith("app.") or host == "app.qodo.ai" or not is_allowed_host(host):
        return None
    return "https://qodo-platform." + host[len("app."):]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # surface 3xx as HTTPError instead of resending the key elsewhere


def _default_opener():
    return urllib.request.build_opener(_NoRedirect()).open


class Client:
    def __init__(self, base, key, opener=None):
        self.base, self.key = validate_base(base), key
        self.open = opener or _default_opener()

    def get(self, path, params=None):
        url = f"{self.base}/billing/v1/{path}" + (f"?{urllib.parse.urlencode(params, doseq=True)}" if params else "")
        req = urllib.request.Request(url, headers={"Authorization": f"Bearer {self.key}"})
        try:
            with self.open(req, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 409:
                # Qodo's docs: confirm the tenant host, don't forward credentials automatically.
                try:
                    hint = json.loads(e.read().decode(errors="replace")).get("detail", {}).get("redirectTo", "")
                except (ValueError, AttributeError):
                    hint = ""
                target = tenant_base(hint)
                if target and target != self.base:
                    raise ExportError(f"This key belongs to another Qodo tenant. If {target} is your organization's "
                                      f"tenant, set QODO_API_BASE={target} and run again. The key was not sent there.")
                raise ExportError("The API key was not accepted for any tenant. Create a fresh key in the Qodo portal.")
            if e.code == 401:
                raise ExportError(f"HTTP 401 from {self.base}: the key was rejected. Check that it is current, "
                                  f"copied whole, and meant for this host.")
            if e.code == 403:
                raise ExportError(f"HTTP 403 from {self.base}: the key was accepted but this data was refused. "
                                  f"The usage breakdown is limited to the account's billing owner (and the org "
                                  f"owner for the per-person split).")
            if 300 <= e.code < 400:
                raise ExportError(f"HTTP {e.code} redirect from {self.base}; not followed, so the key stays on "
                                  f"this host. Check QODO_API_BASE.")
            raise


def review_row(item):
    person = item.get("person") or {}
    row = {c: item.get(c) for c in CSV_COLUMNS}
    row["person"], row["personKind"] = person.get("label"), person.get("kind")
    return row


def _iso(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_window(client, lo, hi):
    """All review rows in [lo, hi). Splits the window when the server truncates it."""
    rows, cursor = [], None
    while True:
        params = {"start_date": _iso(lo), "end_date": _iso(hi), "limit": 100, **({"cursor": cursor} if cursor else {})}
        page = client.get("metering/breakdown/reviews", params)
        if page.get("isTruncated"):
            if hi - lo <= MIN_WINDOW:
                raise ExportError(f"The server truncated the reviews for {_iso(lo)} to {_iso(hi)} even at the "
                                  f"smallest window. Nothing was written; try a shorter date range or contact Qodo.")
            mid = lo + (hi - lo) / 2
            return fetch_window(client, lo, mid) + fetch_window(client, mid, hi)  # drop this partial buffer
        rows += page.get("reviews", [])
        if not page.get("hasMore"):
            return rows
        nxt = page.get("nextCursor")
        if not nxt or nxt == cursor:
            raise ExportError(f"The server said more reviews follow for {_iso(lo)} to {_iso(hi)} but gave no "
                              f"usable cursor. Nothing was written; try a shorter date range.")
        cursor = nxt


def fetch_reviews(client, start, end):
    # One query stops at ~10,100 rows (isTruncated), so go week by week and split further if needed.
    rows, t, stop = [], dt.datetime.combine(start, dt.time()), dt.datetime.combine(end, dt.time())
    while t < stop:
        nxt = min(t + dt.timedelta(days=7), stop)
        rows += fetch_window(client, t, nxt)
        t = nxt
    return rows


def check_dates(start, end):
    if end <= start:
        raise ExportError("--end must be later than --start (the end date is exclusive).")
    if (end - start).days > 366:
        raise ExportError("Daily buckets cover at most 366 days; split the range.")


def private_dir(path):
    """Create path owner-only, or check that an existing one isn't open to other users."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    st = path.stat()
    if hasattr(os, "getuid") and st.st_uid != os.getuid():
        raise ExportError(f"{path} belongs to another user; choose a directory you own.")
    if st.st_mode & (stat.S_IRWXG | stat.S_IRWXO):
        os.chmod(path, 0o700)
    return path


def write_private(path, text):
    """Write text to a new owner-only file (0600 from creation, never reusing old permissions)."""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", newline="") as f:
        f.write(text)


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_export(out, meta, files):
    """Stage every file in a private temp dir, then move them in with meta.json last."""
    private_dir(out)
    stage = Path(tempfile.mkdtemp(prefix=".staging-", dir=out))
    try:
        for name, text in files.items():
            write_private(stage / name, text)
        meta = {**meta, "files": {name: sha256(stage / name) for name in files}}
        write_private(stage / "meta.json", json.dumps(meta, indent=1))
        old_meta = out / "meta.json"
        if old_meta.exists():
            old_meta.unlink()  # no stale meta can vouch for a half-replaced set
        for name in files:
            os.replace(stage / name, out / name)
        os.replace(stage / "meta.json", out / "meta.json")
    finally:
        shutil.rmtree(stage, ignore_errors=True)


def export(client, start, end, out, today=None):
    check_dates(start, end)
    today = today or dt.datetime.now(dt.timezone.utc).date()
    recent_start = today - dt.timedelta(days=RECENT_DAYS)
    rng = {"start_date": f"{start}T00:00:00Z", "end_date": f"{end}T00:00:00Z"}
    recent_rng = {"start_date": f"{recent_start}T00:00:00Z", "end_date": f"{today}T00:00:00Z"}

    balance = client.get("quota/balance")
    analytics = client.get("metering/breakdown/analytics",
                           {**rng, "metric": "credits", "granularity": "day", "include": "person"})
    recent = client.get("metering/breakdown/analytics", {**recent_rng, "metric": "credits", "granularity": "day"})
    reviews = fetch_reviews(client, start, end)

    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    w.writeheader()
    w.writerows(review_row(r) for r in reviews)
    meta = {"start": str(start), "end": str(end), "api_base": client.base, "as_of": analytics.get("asOf"),
            "recent_window": {"start": str(recent_start), "end": str(today)}}
    write_export(out, meta, {"balance.json": json.dumps(balance, indent=1), "analytics.json": json.dumps(analytics, indent=1),
                             "recent.json": json.dumps(recent, indent=1), "reviews.json": json.dumps(reviews, indent=1),
                             "reviews.csv": buf.getvalue()})
    return reviews, analytics


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--start", help="YYYY-MM-DD, inclusive (UTC)")
    p.add_argument("--end", help="YYYY-MM-DD, exclusive (UTC)")
    p.add_argument("--out", default="qodo-usage")
    p.add_argument("--selftest", action="store_true")
    a = p.parse_args()
    if a.selftest:
        return selftest()
    if not (a.start and a.end):
        p.error("--start and --end are required")
    try:
        start, end = dt.date.fromisoformat(a.start), dt.date.fromisoformat(a.end)
        check_dates(start, end)
        if not os.environ.get("QODO_API_KEY"):
            raise ExportError("Set QODO_API_KEY to the billing owner's Qodo API key (from a secret manager or "
                              "protected environment, not typed into the command).")
        client = Client(os.environ.get("QODO_API_BASE", DEFAULT_BASE), os.environ["QODO_API_KEY"])
        out = Path(a.out)
        reviews, analytics = export(client, start, end, out)
    except ExportError as e:
        sys.exit(str(e))
    print(f"{len(reviews)} review runs, {analytics['totals']['credits']:.0f} credits -> {out}/")


def selftest():
    import email.message

    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            self.close()

    def err(url, code, body=b"{}"):
        return urllib.error.HTTPError(url, code, "x", email.message.Message(), io.BytesIO(body))

    def fake(handler):
        calls = []

        def opener(req, timeout=None):
            calls.append(req.full_url)
            out = handler(urllib.parse.urlparse(req.full_url), req)
            if isinstance(out, Exception):
                raise out
            return Resp(json.dumps(out).encode())
        return opener, calls

    def raises(fn, text):
        try:
            fn()
        except ExportError as e:
            assert text in str(e), str(e)
            return str(e)
        raise AssertionError(f"expected ExportError containing {text!r}")

    # Only https hosts under qodo.ai get the key.
    assert validate_base("https://qodo-platform.qodo.ai/") == "https://qodo-platform.qodo.ai"
    assert validate_base("https://qodo-platform.acme.st.qodo.ai") == "https://qodo-platform.acme.st.qodo.ai"
    for bad in ("http://qodo-platform.qodo.ai", "https://evil.example.com", "https://qodo.ai.evil.com",
                "https://evilqodo.ai", "https://user@qodo-platform.qodo.ai", "https://qodo-platform.qodo.ai/x",
                "https://qodo-platform.qodo.ai:8443"):
        raises(lambda b=bad: validate_base(b), "QODO_API_BASE")
    assert tenant_base("https://app.acme.st.qodo.ai/home") == "https://qodo-platform.acme.st.qodo.ai"
    assert tenant_base("https://app.qodo.ai/signin") is None
    assert tenant_base("https://app.evil.example.com/") is None
    assert tenant_base("http://app.acme.st.qodo.ai/") is None

    # A 409 names the tenant but never resends the key there.
    hint = json.dumps({"detail": {"redirectTo": "https://app.acme.st.qodo.ai/x"}}).encode()
    opener, calls = fake(lambda u, r: err(r.full_url, 409, hint))
    msg = raises(lambda: Client(DEFAULT_BASE, "k3y", opener).get("quota/balance"),
                 "QODO_API_BASE=https://qodo-platform.acme.st.qodo.ai")
    assert len(calls) == 1 and "k3y" not in msg
    opener, calls = fake(lambda u, r: err(r.full_url, 409, json.dumps({"detail": {"redirectTo": "https://app.evil.com/"}}).encode()))
    raises(lambda: Client(DEFAULT_BASE, "k", opener).get("quota/balance"), "not accepted for any tenant")
    assert len(calls) == 1
    # 401 and 403 get different advice, and raw bodies aren't echoed.
    opener, _ = fake(lambda u, r: err(r.full_url, 401, b"secret-body"))
    assert "secret-body" not in raises(lambda: Client(DEFAULT_BASE, "k", opener).get("x"), "rejected")
    opener, _ = fake(lambda u, r: err(r.full_url, 403, b"secret-body"))
    assert "secret-body" not in raises(lambda: Client(DEFAULT_BASE, "k", opener).get("x"), "billing owner")
    opener, _ = fake(lambda u, r: err(r.full_url, 302))
    raises(lambda: Client(DEFAULT_BASE, "k", opener).get("x"), "not followed")
    assert _NoRedirect().redirect_request(None, None, 302, "", {}, "https://evil.example.com") is None

    # Truncated windows are split and refetched, and the partial buffer is dropped.
    def reviews_handler(u, r):
        q = urllib.parse.parse_qs(u.query)
        lo, hi = (dt.datetime.strptime(q[k][0], "%Y-%m-%dT%H:%M:%SZ") for k in ("start_date", "end_date"))
        if hi - lo > dt.timedelta(days=2):
            return {"reviews": [{"requestId": "partial"}], "isTruncated": True, "hasMore": False}
        if "cursor" not in q:
            return {"reviews": [{"requestId": f"{lo}-a"}], "hasMore": True, "nextCursor": "c1"}
        return {"reviews": [{"requestId": f"{lo}-b"}], "hasMore": False}
    opener, _ = fake(reviews_handler)
    ids = [x["requestId"] for x in fetch_reviews(Client(DEFAULT_BASE, "k", opener), dt.date(2026, 11, 1), dt.date(2026, 11, 8))]
    assert ids and "partial" not in ids and len(ids) == len(set(ids)) and len(ids) % 2 == 0, ids
    # Still truncated at the smallest window: fail.
    opener, _ = fake(lambda u, r: {"reviews": [], "isTruncated": True})
    raises(lambda: fetch_reviews(Client(DEFAULT_BASE, "k", opener), dt.date(2026, 11, 1), dt.date(2026, 11, 2)), "smallest window")
    # hasMore with no usable cursor is incomplete, not done.
    opener, _ = fake(lambda u, r: {"reviews": [{"requestId": "x"}], "hasMore": True, "nextCursor": None})
    raises(lambda: fetch_reviews(Client(DEFAULT_BASE, "k", opener), dt.date(2026, 11, 1), dt.date(2026, 11, 2)), "usable cursor")

    raises(lambda: check_dates(dt.date(2026, 11, 1), dt.date(2026, 11, 1)), "later than")
    raises(lambda: check_dates(dt.date(2026, 11, 2), dt.date(2026, 11, 1)), "later than")

    # Full export: owner-only files, meta.json last with a hash per file, no staging left behind.
    def api(u, r):
        if u.path.endswith("quota/balance"):
            return {"credits": {"current": 10, "maximum": 100}}
        if u.path.endswith("analytics"):
            return {"buckets": [], "asOf": "2026-11-03T00:00:00Z", "totals": {"credits": 0}}
        return {"reviews": [{"requestId": "r1", "person": {"label": "a@b.c", "kind": "user"}}], "hasMore": False}
    opener, _ = fake(api)
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "usage"
        out.mkdir(mode=0o755)
        export(Client(DEFAULT_BASE, "k", opener), dt.date(2026, 11, 1), dt.date(2026, 11, 3), out, today=dt.date(2026, 11, 3))
        meta = json.loads((out / "meta.json").read_text())
        assert set(meta["files"]) == set(EXPORT_FILES), meta
        assert all(sha256(out / n) == h for n, h in meta["files"].items())
        if os.name == "posix":
            assert stat.S_IMODE(out.stat().st_mode) == 0o700
            assert all(stat.S_IMODE((out / n).stat().st_mode) == 0o600 for n in (*EXPORT_FILES, "meta.json"))
        assert not any(p.name.startswith(".staging-") for p in out.iterdir())
    print("ok")


if __name__ == "__main__":
    sys.exit(main())
