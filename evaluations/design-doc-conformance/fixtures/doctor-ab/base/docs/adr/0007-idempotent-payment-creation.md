# ADR-0007: Idempotent payment creation

Status: Accepted

## Context

Checkout clients retry `POST /payments` on network errors. Without
idempotency a retry can charge the customer twice.

## Decision

1. Clients must send an `Idempotency-Key` header on `POST /payments`.
   Requests without it are rejected with `400`.
2. The service stores the key with a hash of the request body and the
   response it returned. Keys are retained for 24 hours.
3. A repeated key with the same body returns the stored status code and body.
   The gateway is not called again, whatever the stored outcome was.
4. A repeated key with a different body is rejected with `422`.
5. Amounts are integer minor units (`amount_minor`, for example cents).
   Floating-point amounts must not be accepted or stored.
6. The payment is persisted in state `pending` before the gateway is called,
   so a crash between the two can be reconciled (ADR-0005) and never charges
   twice.

## Out of scope

Refunds. They need their own idempotency rules and are proposed in
ADR-0008, which is not yet accepted. No refund endpoint is exposed until it is.
