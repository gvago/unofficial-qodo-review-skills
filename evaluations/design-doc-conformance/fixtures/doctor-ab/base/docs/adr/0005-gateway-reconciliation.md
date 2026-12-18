# ADR-0005: Gateway reconciliation

Status: Accepted

A gateway timeout leaves the payment in state `pending`. The reconciliation
job queries the gateway for every `pending` payment older than five minutes
and moves it to `succeeded` or `failed`. Request handlers never retry a
timed-out charge themselves.
