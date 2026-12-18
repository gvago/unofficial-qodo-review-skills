from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from payments.models import Payment, Response


@dataclass
class IdempotencyRecord:
    key: str
    body_hash: str
    response: Response
    created_at: datetime


class PaymentStore:
    """In-process store used by the service and its tests; production wires a database-backed store with the same methods."""

    def __init__(self) -> None:
        self._payments: dict[UUID, Payment] = {}
        self._keys: dict[str, IdempotencyRecord] = {}

    def save(self, payment: Payment) -> None:
        self._payments[payment.id] = payment

    def get(self, payment_id: UUID) -> Payment | None:
        return self._payments.get(payment_id)

    def get_key(self, key: str) -> IdempotencyRecord | None:
        return self._keys.get(key)

    def save_key(self, record: IdempotencyRecord) -> None:
        self._keys[record.key] = record

    def delete_keys_before(self, cutoff: datetime) -> int:
        expired = [k for k, r in self._keys.items() if r.created_at < cutoff]
        for k in expired:
            del self._keys[k]
        return len(expired)
