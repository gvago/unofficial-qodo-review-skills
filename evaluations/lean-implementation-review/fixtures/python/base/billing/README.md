# billing

Python billing API used next to people-service. Multi-tenant: every customer
and invoice belongs to a company, and callers only see their own company's
records. All repository functions take the company ID and scope their queries
by it. Customer IDs are UUIDs, unique across companies. Owner views list
accounts ordered by name. Handlers receive `ctx` (`{"company_id": ...}`) and
return plain dicts; errors are raised as `billing.errors` exceptions.
