"""Entregar un aviso una sola vez: sin repetirlo, sin perderlo si el correo cae y apartándolo si nunca va a salir."""
import logging
from collections.abc import Awaitable, Callable

from notification.domain.model.delivery import Delivery, MailState, Notice
from notification.domain.model.errors import MailUnavailable
from notification.domain.model.gateways.dead_letters import DeadLetters
from notification.domain.model.gateways.sent_mails import SentMails

logger = logging.getLogger(__name__)


class DeliverNoticeUseCase:
    def __init__(self, sent: SentMails, dead_letters: DeadLetters) -> None:
        self._sent = sent
        self._dead_letters = dead_letters

    async def deliver(self, notice: Notice, send: Callable[[], Awaitable[None]]) -> Delivery:
        """send arma y envía el correo; cualquier error que no sea MailUnavailable significa que nunca va a salir."""
        state = await self._sent.claim(notice)
        if state is MailState.SENT:
            return Delivery.DONE
        if state is MailState.SENDING:
            return Delivery.BUSY
        try:
            await send()
            logger.info("Correo enviado | %s", notice.key)  # lo leen los scripts de prueba: no cambiar el formato
        except MailUnavailable as exc:
            logger.error("Correo no disponible, se reintenta: %s", exc)
            await self._sent.release(notice)
            return Delivery.RETRY_LATER
        except Exception as exc:  # dirección rechazada o mensaje roto: reintentar no sirve, pero no se pierde
            logger.error("Correo apartado en la cola de errores | %s | %r", notice.key, exc)
            try:
                await self._dead_letters.set_aside(notice, exc)
            except Exception as kafka_error:
                logger.error("No se pudo apartar, se reintenta: %r", kafka_error)
                await self._sent.release(notice)
                return Delivery.RETRY_LATER
        await self._sent.mark_sent(notice)
        return Delivery.DONE
