"""Entrada del evento auth.password_reset_requested: lo traduce al dominio y llama al caso de uso."""
from collections.abc import Awaitable, Callable
from typing import Any

from notification.domain.model.password_reset import PasswordReset
from notification.domain.usecase.notify_password_reset import NotifyPasswordResetUseCase


def password_reset_from_event(event: dict[str, Any]) -> PasswordReset:
    return PasswordReset(email=event["user_email"], customer_name=event["customer_name"], token=event["reset_token"])


def on_password_reset_requested(use_case: NotifyPasswordResetUseCase) -> Callable[[dict[str, Any]], Awaitable[None]]:
    """El manejador que el consumidor de Kafka llama con cada evento ya validado."""
    async def handle(event: dict[str, Any]) -> None:
        await use_case.notify(password_reset_from_event(event))
    return handle
