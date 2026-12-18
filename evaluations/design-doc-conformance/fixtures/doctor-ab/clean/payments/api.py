import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from payments.gateway import GatewayClient, GatewayTimeout
from payments.models import Payment, Response
from payments.store import IdempotencyRecord, PaymentStore

IDEMPOTENCY_TTL = timedelta(hours=24)


def handle_create_payment(store: PaymentStore, gateway: GatewayClient, headers: dict, body: dict) -> Response:
    key = headers.get("Idempotency-Key")
    if not key:
        return Response(400, {"error": "Idempotency-Key header is required"})
    body_hash = _body_hash(body)

    existing = store.get_key(key)
    if existing is not None:
        if existing.body_hash != body_hash:
            return Response(422, {"error": "idempotency key reused with a different request"})
        return existing.response

    amount_minor = body.get("amount_minor")
    if not isinstance(amount_minor, int) or isinstance(amount_minor, bool) or amount_minor <= 0:
        return Response(400, {"error": "amount_minor must be a positive integer"})

    payment = Payment(
        amount_minor=amount_minor,
        currency=body["currency"],
        customer_id=body["customer_id"],
    )
    store.save(payment)
    try:
        payment.status = gateway.charge(payment)
    except GatewayTimeout:
        payment.status = "pending"
    store.save(payment)

    response = Response(201 if payment.status != "pending" else 202, _payment_body(payment))
    store.save_key(IdempotencyRecord(key, body_hash, response, datetime.now(timezone.utc)))
    return response


def handle_get_payment(store: PaymentStore, payment_id: str) -> Response:
    try:
        pid = UUID(payment_id)
    except ValueError:
        return Response(400, {"error": "invalid payment id"})
    payment = store.get(pid)
    if payment is None:
        return Response(404, {"error": "not found"})
    return Response(200, _payment_body(payment))


def purge_expired_keys(store: PaymentStore, now: datetime) -> int:
    return store.delete_keys_before(now - IDEMPOTENCY_TTL)


def _body_hash(body: dict) -> str:
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def _payment_body(payment) -> dict:
    return {
        "id": str(payment.id),
        "status": payment.status,
        "amount_minor": payment.amount_minor,
        "currency": payment.currency,
    }

