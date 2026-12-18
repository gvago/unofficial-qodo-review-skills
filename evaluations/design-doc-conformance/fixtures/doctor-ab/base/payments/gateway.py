from payments.models import Payment


class GatewayTimeout(Exception):
    pass


class GatewayClient:
    def __init__(self, transport) -> None:
        self._transport = transport

    def charge(self, payment: Payment) -> str:
        """Return "succeeded" or "failed"; raise GatewayTimeout when the outcome is unknown."""
        return self._transport.post_charge(
            payment_id=str(payment.id),
            amount_minor=payment.amount_minor,
            currency=payment.currency,
        )
