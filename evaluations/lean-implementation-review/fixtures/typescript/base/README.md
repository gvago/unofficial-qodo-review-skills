# people-service

Small HR "people" API. Multi-tenant: every employee, salary and time-off
record belongs to a company, and a caller may only read or change records of
their own company (`req.user.companyId`). All data-access functions take the
company ID and scope their queries by it.

Employee IDs are UUIDs, unique across all companies. Manager views list
reports ordered by name.

Serves many companies at once behind a load balancer.
