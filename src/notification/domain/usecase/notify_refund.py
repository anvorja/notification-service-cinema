"""Avisar a quien canceló que su dinero ya se devolvió."""
import logging

from notification.domain.model.gateways.mailer import Mailer
from notification.domain.model.refund import RefundConfirmation

logger = logging.getLogger(__name__)


class NotifyRefundUseCase:
    def __init__(self, mailer: Mailer) -> None:
        self._mailer = mailer

    async def notify(self, refund: RefundConfirmation) -> None:
        """Lanza MailUnavailable si hay que intentarlo más tarde, o MailRejected si nunca va a salir."""
        logger.info("Correo de reembolso | order_id=%s", refund.order_id)
        await self._mailer.send_refund_confirmation(refund)
