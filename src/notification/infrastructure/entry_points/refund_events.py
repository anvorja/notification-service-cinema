"""
Entrada del evento order.refunded: lo traduce al modelo del dominio y llama al caso de uso. El evento llega ya
validado contra su schema, así que los campos obligatorios están; los opcionales pueden faltar.
"""
from collections.abc import Awaitable, Callable
from typing import Any

from notification.domain.model.refund import RefundConfirmation
from notification.domain.usecase.notify_refund import NotifyRefundUseCase
from notification.infrastructure.entry_points.purchase_events import moment


def refund_from_event(event: dict[str, Any]) -> RefundConfirmation:
    return RefundConfirmation(
        order_id=event["order_id"],
        email=event["user_email"],
        quantity=event["quantity"],
        total_amount=event["total_amount"],
        customer_name=event.get("customer_name"),
        movie_title=event.get("movie_title"),
        transaction_id=event.get("transaction_id"),
        cancelled_at=moment(event.get("cancelled_at")),
    )


def on_order_refunded(use_case: NotifyRefundUseCase) -> Callable[[dict[str, Any]], Awaitable[None]]:
    """El manejador que el consumidor de Kafka llama con cada evento ya validado."""
    async def handle(event: dict[str, Any]) -> None:
        await use_case.notify(refund_from_event(event))
    return handle
