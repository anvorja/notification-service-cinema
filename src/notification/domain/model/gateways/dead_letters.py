"""Puerto: apartar un aviso que nunca va a salir (dirección rechazada, mensaje roto) para revisarlo y reenviarlo."""
from typing import Protocol

from notification.domain.model.delivery import Notice


class DeadLetters(Protocol):
    async def set_aside(self, notice: Notice, error: Exception) -> None:
        """Lanza una excepción si no pudo apartarlo: entonces se reintenta y nada se pierde."""
        ...
