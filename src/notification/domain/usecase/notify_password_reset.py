"""Mandar el enlace para cambiar la contraseña. Va en su propio grupo de consumidores: no espera detrás de las compras."""
import logging

from notification.domain.model.gateways.mailer import Mailer
from notification.domain.model.password_reset import PasswordReset

logger = logging.getLogger(__name__)


class NotifyPasswordResetUseCase:
    def __init__(self, mailer: Mailer) -> None:
        self._mailer = mailer

    async def notify(self, reset: PasswordReset) -> None:
        """Lanza MailUnavailable si hay que intentarlo más tarde, o MailRejected si nunca va a salir."""
        logger.info("Correo para cambiar la contraseña")  # sin el token ni la dirección: abren la cuenta
        await self._mailer.send_password_reset(reset)
