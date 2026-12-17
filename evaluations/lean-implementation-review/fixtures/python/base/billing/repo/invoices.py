from billing.db import pool


def list_for_customers(company_id: str, customer_ids: list[str], year: int) -> list[dict]:
    """Rows: {"id", "customer_id", "amount_cents", "status" ("open"|"paid"|"void"), "issued_on" (date)}."""
    return pool.query(
        "SELECT i.* FROM invoices i JOIN customers c ON c.id = i.customer_id"
        " WHERE c.company_id = %s AND i.customer_id = ANY(%s) AND i.year = %s",
        (company_id, customer_ids, year),
    )
