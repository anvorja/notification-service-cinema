"""Puerto: enviar los correos. El adaptador decide cómo se ven (plantilla) y por dónde salen (SMTP)."""
from typing import Protocol

from notification.domain.model.purchase import PurchaseConfirmation


class Mailer(Protocol):
    async def send_purchase_confirmation(self, purchase: PurchaseConfirmation) -> None:
        """Envía el correo con las boletas. Lanza MailUnavailable (reintentable) o MailRejected (definitivo)."""
        ...
