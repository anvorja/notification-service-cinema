"""Una compra cancelada a la que ya se le devolvió el dinero."""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class RefundConfirmation:
    """El aviso de un reembolso: a quién va, qué se canceló y cuándo."""
    order_id: int
    email: str
    quantity: int
    total_amount: float
    customer_name: str | None = None
    movie_title: str | None = None
    transaction_id: str | None = None
    cancelled_at: datetime | None = None
