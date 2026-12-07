"""Puerto: enviar los correos. El adaptador decide cómo se ven (plantilla) y por dónde salen (SMTP)."""
from typing import Protocol

from notification.domain.model.password_reset import PasswordReset
from notification.domain.model.purchase import PurchaseConfirmation
from notification.domain.model.refund import RefundConfirmation


class Mailer(Protocol):
    async def send_purchase_confirmation(self, purchase: PurchaseConfirmation) -> None:
        """Envía el correo con las boletas. Lanza MailUnavailable (reintentable) o MailRejected (definitivo)."""
        ...

    async def send_refund_confirmation(self, refund: RefundConfirmation) -> None:
        """Envía el correo que confirma la devolución del dinero. Mismos errores que el de compra."""
        ...

    async def send_password_reset(self, reset: PasswordReset) -> None:
        """Envía el enlace para cambiar la contraseña. Mismos errores que los demás."""
        ...
