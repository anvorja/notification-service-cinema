"""Avisar a quien compró: le llega un correo con una boleta (y su QR) por cada silla."""
import logging

from notification.domain.model.gateways.mailer import Mailer
from notification.domain.model.purchase import PurchaseConfirmation

logger = logging.getLogger(__name__)


class NotifyPurchaseUseCase:
    def __init__(self, mailer: Mailer) -> None:
        self._mailer = mailer

    async def notify(self, purchase: PurchaseConfirmation) -> None:
        """Lanza MailUnavailable si hay que intentarlo más tarde, o MailRejected si nunca va a salir."""
        logger.info("Correo de compra | order_id=%s | boletas=%s", purchase.order_id,
                    [ticket.code for ticket in purchase.tickets])
        await self._mailer.send_purchase_confirmation(purchase)
