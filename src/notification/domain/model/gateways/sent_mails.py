"""Puerto: recordar qué avisos ya salieron, para no enviar dos veces el mismo."""
from typing import Protocol

from notification.domain.model.delivery import MailState, Notice


class SentMails(Protocol):
    async def claim(self, notice: Notice) -> MailState:
        """Lo toma para enviarlo. PENDING: le toca a quien pregunta (y también si no se puede saber)."""
        ...

    async def mark_sent(self, notice: Notice) -> None: ...

    async def release(self, notice: Notice) -> None:
        """Lo suelta sin enviar, para que se reintente."""
        ...
