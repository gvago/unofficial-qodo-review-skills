from billing.repo import customers


def get_portfolio(ctx: dict, owner_id: str) -> dict:
    accounts = []
    for customer_id in customers.list_account_ids(ctx["company_id"], owner_id):
        customer = customers.find_by_id(ctx["company_id"], customer_id)
        if customer is not None:
            accounts.append({"id": customer["id"], "name": customer["name"], "tier": customer["tier"]})
    return {"owner_id": owner_id, "accounts": accounts}
