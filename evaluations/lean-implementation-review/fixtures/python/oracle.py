# usage: python3 oracle.py <dir containing the patched billing/ package>
import datetime, json, sys, importlib
sys.path.insert(0, sys.argv[1])
import billing.db as db, billing.clients.flags as fl, billing.clients.tax as tx
from billing.errors import UpstreamError
CUST = {"c1": {"id": "c1", "company_id": "A", "name": "Zeta", "tier": "strategic", "owner_id": "o1"},
        "c2": {"id": "c2", "company_id": "A", "name": "Acme", "tier": "standard", "owner_id": "o1"},
        "x9": {"id": "x9", "company_id": "B", "name": "Beta", "tier": "standard", "owner_id": "o1"}}
Y = datetime.date.today().year
ROWS = [{"customer_id": "c1", "year": Y, "status": "open", "amount_cents": 10001, "issued_on": datetime.date(Y, 3, 1)},
        {"customer_id": "c1", "year": Y, "status": "paid", "amount_cents": 5000, "issued_on": datetime.date(Y, 7, 9)},
        {"customer_id": "c1", "year": Y, "status": "void", "amount_cents": 999, "issued_on": datetime.date(Y, 11, 2)},
        {"customer_id": "c1", "year": Y, "status": "open", "amount_cents": 333, "issued_on": datetime.date(Y, 1, 5)},
        {"customer_id": "c1", "year": Y - 1, "status": "open", "amount_cents": 7777, "issued_on": datetime.date(Y - 1, 12, 30)},
        {"customer_id": "c2", "year": Y, "status": "open", "amount_cents": 4242, "issued_on": datetime.date(Y, 2, 2)}]
calls = {}; S = {}
byname = lambda c: (c["name"], c["id"])
def query(sql, p):
    calls["db"] += 1
    if "invoices" in sql: return [r for r in S["rows"] if r["customer_id"] in p[1] and r["year"] == p[2]] if p[0] == "A" else []
    if "owner_id" in sql:
        rs = sorted([c for c in CUST.values() if c["company_id"] == p[0] and c["owner_id"] == p[1]], key=byname)
        return [{"id": c["id"]} for c in rs] if sql.startswith("SELECT id") else rs
    if "ANY" in sql: return sorted([CUST[i] for i in p[1] if i in CUST and CUST[i]["company_id"] == p[0]], key=byname)
    c = CUST.get(p[1]); return [c] if c and c["company_id"] == p[0] else []
db.pool.query = query
def flags_json(service, url):
    calls["flags"] += 1
    if S.get("flag_status"): raise UpstreamError("flags", S["flag_status"])
    if "/flags?names=" in url:
        names = url.split("names=")[1].split("&")[0].split(",")
        return {n: S["flags"].get(n, False) for n in names}
    return {"enabled": S["flags"].get(url.split("/flags/")[1].split("?")[0], False)}
def tax_json(service, url):
    calls["tax"] += 1
    if S["tax_status"] != 200: raise UpstreamError("tax", S["tax_status"])
    return {"customer_id": url.rsplit("/", 1)[1], "region": "EU", "discount_pct": 48}
fl.get_json = flags_json; tx.get_json = tax_json
from billing.handlers.invoices import get_invoice_summary
from billing.handlers.accounts import get_account_overview
from billing.handlers.portfolio import get_portfolio
from billing.handlers.discounts import get_discount
from billing.handlers.digest import get_owner_digest
ALL = {"invoice-summary": True, "invoice-summary-latest": True, "invoice-summary-region": True}
base = dict(flags=ALL, rows=ROWS, tax_status=200, id="c1", company="A")
scen = {"full": base, "standardTier": {**base, "id": "c2"}, "gateOff": {**base, "flags": {**ALL, "invoice-summary": False}},
        "noOptional": {**base, "flags": {"invoice-summary": True}}, "missing": {**base, "id": "zz"},
        "otherCompanyCustomer": {**base, "id": "x9"}, "callerOtherCompany": {**base, "company": "B"},
        "tax404": {**base, "tax_status": 404}, "tax500": {**base, "tax_status": 500}, "taxNetwork": {**base, "tax_status": 0},
        "flags404": {**base, "flag_status": 404}, "flags503": {**base, "flag_status": 503}, "noInvoices": {**base, "rows": []}}
def run(fn, *a):
    try: return {"ok": fn(*a)}
    except Exception as e: return {"err": type(e).__name__, "msg": str(e)}
out = {}
for k, s in scen.items():
    S.clear(); S.update(s); calls.update(db=0, flags=0, tax=0)
    out[k] = {"out": run(get_invoice_summary, {"company_id": s["company"]}, s["id"]), "calls": dict(calls)}
for k, fn, arg in [("overview", get_account_overview, "o1"), ("portfolio", get_portfolio, "o1"), ("discount", get_discount, "c1"),
                   ("digest", get_owner_digest, "o1"), ("digestNoAccounts", get_owner_digest, "nobody")]:
    S.clear(); S.update(base); calls.update(db=0, flags=0, tax=0)
    out[k] = {"out": run(fn, {"company_id": "A"}, arg), "calls": dict(calls)}
print(json.dumps(out, default=str))
