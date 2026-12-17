from billing.clients.tax import get_tax_profile
from billing.errors import NotFoundError
from billing.repo import customers


def discount_pct_for(company_id: str, customer_id: str) -> int:
    """Contract discount in percent; strategic accounts get 5 points on top, capped at 50."""
    customer = customers.find_by_id(company_id, customer_id)
    if customer is None:
        raise NotFoundError("customer")
    profile = get_tax_profile(company_id, customer["id"])
    bonus = 5 if customer["tier"] == "strategic" else 0
    return min(profile["discount_pct"] + bonus, 50)
