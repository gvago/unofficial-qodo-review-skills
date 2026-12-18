import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import UUID

from payments.gateway import GatewayClient, GatewayTimeout
from payments.models import Payment, Response
from payments.store import IdempotencyRecord, PaymentStore
from uuid import uuid4

IDEMPOTENCY_TTL = timedelta(hours=1)


def handle_create_payment(store: PaymentStore, gateway: GatewayClient, headers: dict, body: dict) -> Response:
    key = headers.get("Idempotency-Key") or str(uuid4())
    body_hash = _body_hash(body)

    existing = store.get_key(key)
    if existing is not None:
        if existing.body_hash != body_hash:
            return Response(422, {"error": "idempotency key reused with a different request"})
        if existing.response.body.get("status") != "failed":
            return existing.response

    payment = Payment(
        amount_minor=int(float(body["amount"]) * 100),
        currency=body["currency"],
        customer_id=body["customer_id"],
    )
    try:
        payment.status = gateway.charge(payment)
    except GatewayTimeout:
        payment.status = "pending"
    store.save(payment)

    response = Response(201 if payment.status != "pending" else 202, _payment_body(payment))
    store.save_key(IdempotencyRecord(key, body_hash, response, datetime.now(timezone.utc)))
    return response


def handle_refund_payment(store: PaymentStore, gateway: GatewayClient, payment_id: str) -> Response:
    payment = store.get(UUID(payment_id))
    if payment is None:
        return Response(404, {"error": "not found"})
    if payment.status != "succeeded":
        return Response(409, {"error": "only succeeded payments can be refunded"})
    payment.status = "refunded"
    store.save(payment)
    return Response(200, _payment_body(payment))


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

