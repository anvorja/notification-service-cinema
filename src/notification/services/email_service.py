# src/notification/services/email_service.py — LEGADO: los correos de reembolso y de contraseña. El de compra ya pasó
# al dominio (domain/usecase/notify_purchase.py) y al adaptador SMTP; estos lo usan para salir y pasan en sus propios PR.
from datetime import datetime, timezone

from notification.app_service.container import mailer
from notification.core.config import settings
from notification.domain.model.errors import MailRejected as EmailRejected  # noqa: F401  (nombres de antes)
from notification.domain.model.errors import MailUnavailable as EmailUnavailable  # noqa: F401
from notification.infrastructure.driven_adapters.smtp_mailer import BOGOTA as _BOGOTA_TZ
from notification.infrastructure.driven_adapters.smtp_mailer import format_currency as _format_currency
from notification.infrastructure.driven_adapters.smtp_mailer import templates as _template_env


def _format_datetime(iso_str: str) -> tuple[str, str]:
    """Returns (date_str, time_str) in Bogotá timezone from an ISO datetime string."""
    try:
        dt = datetime.fromisoformat(iso_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_bogota = dt.astimezone(_BOGOTA_TZ)
        return dt_bogota.strftime("%d/%m/%Y"), dt_bogota.strftime("%H:%M")
    except Exception:
        return "N/A", "N/A"


async def send_refund_confirmation(event: dict) -> None:
    """
    Envía email de confirmación de reembolso desde un evento order.refunded.

    Expected event keys:
        order_id, user_email, customer_name (optional),
        movie_title (optional), quantity, total_amount,
        transaction_id, refund_id (optional)
    """
    cancel_date, _ = _format_datetime(event.get("cancelled_at", ""))
    if cancel_date == "N/A":
        cancel_date = datetime.now().strftime("%d/%m/%Y")

    template_data = {
        "customer_name":  event.get("customer_name", "Cliente"),
        "order_id":       event.get("order_id", "?"),
        "movie_title":    event.get("movie_title", "N/A"),
        "quantity":       event.get("quantity", 0),
        "total_amount":   _format_currency(event.get("total_amount", 0)),
        "transaction_id": event.get("transaction_id", "N/A"),
        "refund_id":      event.get("refund_id", "N/A"),
        "cancel_date":    cancel_date,
        "support_email":  settings.SUPPORT_EMAIL,
        "year":           datetime.now(_BOGOTA_TZ).year,
    }

    template = _template_env.get_template("refund_confirmation.html")
    html = template.render(**template_data)

    subject = f"Reembolso Procesado #{event.get('order_id')} - CinemaPlus"
    await mailer.send(subject, html, event["user_email"])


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
