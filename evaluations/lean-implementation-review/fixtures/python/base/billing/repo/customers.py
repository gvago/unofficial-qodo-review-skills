from billing.db import pool


def find_by_id(company_id: str, customer_id: str) -> dict | None:
    rows = pool.query("SELECT * FROM customers WHERE company_id = %s AND id = %s", (company_id, customer_id))
    return rows[0] if rows else None


def find_by_ids(company_id: str, ids: list[str]) -> list[dict]:
    return pool.query("SELECT * FROM customers WHERE company_id = %s AND id = ANY(%s) ORDER BY name, id", (company_id, ids))


def list_account_ids(company_id: str, owner_id: str) -> list[str]:
    rows = pool.query("SELECT id FROM customers WHERE company_id = %s AND owner_id = %s ORDER BY name, id", (company_id, owner_id))
    return [r["id"] for r in rows]
