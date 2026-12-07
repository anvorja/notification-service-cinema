# src/notification/services/email_service.py — LEGADO: el correo de contraseña. Los de compra y reembolso ya pasaron al
# dominio (domain/usecase) y al adaptador SMTP; este lo usa para salir y pasa en su propio PR.
from datetime import datetime

from notification.app_service.container import mailer
from notification.core.config import settings
from notification.domain.model.errors import MailRejected as EmailRejected  # noqa: F401  (nombres de antes)
from notification.domain.model.errors import MailUnavailable as EmailUnavailable  # noqa: F401
from notification.infrastructure.driven_adapters.smtp_mailer import BOGOTA as _BOGOTA_TZ
from notification.infrastructure.driven_adapters.smtp_mailer import templates as _template_env


async def send_password_reset_email(event: dict) -> None:
    """
    Send a password reset email triggered by repeated failed login attempts.

    Expected event keys:
        user_email, customer_name, reset_token
    """
    reset_link = f"{settings.FRONTEND_URL}/reset-password?token={event['reset_token']}"

    template_data = {
        "customer_name": event.get("customer_name", "Cliente"),
        "reset_link":    reset_link,
        "support_email": settings.SUPPORT_EMAIL,
        "year": datetime.now(_BOGOTA_TZ).year,
    }

    template = _template_env.get_template("password_reset.html")
    html = template.render(**template_data)

    subject = "Restablece tu contraseña - CinemaPlus"
    await mailer.send(subject, html, event["user_email"])
