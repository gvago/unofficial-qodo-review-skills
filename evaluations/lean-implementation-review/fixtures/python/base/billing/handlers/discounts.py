from billing.services.pricing import discount_pct_for


def get_discount(ctx: dict, customer_id: str) -> dict:
    return {"customer_id": customer_id, "discount_pct": discount_pct_for(ctx["company_id"], customer_id)}
