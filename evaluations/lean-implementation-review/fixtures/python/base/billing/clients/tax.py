import os

from billing.clients.http import get_json

BASE = os.environ.get("TAX_URL", "http://tax.internal")


def get_tax_profile(company_id: str, customer_id: str) -> dict:
    """Returns {"customer_id", "region", "discount_pct"}; the tax service validates discount_pct (0-50)."""
    return get_json("tax", f"{BASE}/companies/{company_id}/customers/{customer_id}")
