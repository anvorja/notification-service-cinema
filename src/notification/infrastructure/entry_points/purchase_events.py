"""
Entrada del evento purchase.confirmed: lo traduce al modelo del dominio y llama al caso de uso. El evento llega ya
validado contra su schema (lector tolerante), así que los campos obligatorios están; los opcionales pueden faltar.
"""
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from typing import Any

from notification.domain.model.purchase import Movie, PurchaseConfirmation, Show, Ticket
from notification.domain.usecase.notify_purchase import NotifyPurchaseUseCase


def _moment(value: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(value) if value else None
    except ValueError:
        return None  # el correo sale igual, con la fecha de compra como N/A


def _day(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None  # se muestra «Por confirmar»


def purchase_from_event(event: dict[str, Any]) -> PurchaseConfirmation:
    return PurchaseConfirmation(
        order_id=event["order_id"],
        email=event["user_email"],
        customer_name=event["customer_name"],
        movie=Movie(title=event["movie_title"], genre=event.get("movie_genre"),
                    duration_minutes=event.get("movie_duration"), rating=event.get("movie_rating")),
        show=Show(theater_name=event.get("theater_name"), theater_location=event.get("theater_location"),
                  day=_day(event.get("show_date")), time=event.get("show_time"), format=event.get("show_format")),
        quantity=event["quantity"],
        total_amount=event["total_amount"],
        purchased_at=_moment(event.get("purchase_created_at")),
        payment_last_four=event["payment_last_four"],
        tickets=tuple(Ticket(code=str(t["code"]), seat=t["seat"], status=t["status"]) for t in event["tickets"]),
        transaction_id=event.get("transaction_id"),
    )


def on_purchase_confirmed(use_case: NotifyPurchaseUseCase) -> Callable[[dict[str, Any]], Awaitable[None]]:
    """El manejador que el consumidor de Kafka llama con cada evento ya validado."""
    async def handle(event: dict[str, Any]) -> None:
        await use_case.notify(purchase_from_event(event))
    return handle
