from uuid import UUID

from payments.models import Response
from payments.store import PaymentStore


def handle_get_payment(store: PaymentStore, payment_id: str) -> Response:
    try:
        pid = UUID(payment_id)
    except ValueError:
        return Response(400, {"error": "invalid payment id"})
    payment = store.get(pid)
    if payment is None:
        return Response(404, {"error": "not found"})
    return Response(200, _payment_body(payment))


def _payment_body(payment) -> dict:
    return {
        "id": str(payment.id),
        "status": payment.status,
        "amount_minor": payment.amount_minor,
        "currency": payment.currency,
    }
