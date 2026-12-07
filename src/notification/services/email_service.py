# src/notification/services/email_service.py
#
# Versión desacoplada del email_service del monolito.
# Trabaja con dicts planos del evento Kafka — sin modelos SQLAlchemy ni acceso a BD.
import asyncio
import hashlib
import io
import logging
import os
from datetime import date, datetime, timezone
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

import aiosmtplib
import segno
from jinja2 import Environment, FileSystemLoader, select_autoescape
from zoneinfo import ZoneInfo

from notification.core.config import settings

_BOGOTA_TZ = ZoneInfo("America/Bogota")

logger = logging.getLogger(__name__)

TEMPLATE_DIR = os.path.join(os.path.dirname(__file__), "..", "templates")
_template_env = Environment(
    loader=FileSystemLoader(TEMPLATE_DIR),
    autoescape=select_autoescape(["html", "xml"]),
)


def _format_currency(amount: float) -> str:
    """Como se escribe en Colombia: punto para los miles ($45.700 COP)."""
    return f"${amount:,.0f} COP".replace(",", ".")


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


def _format_show_date(iso_date: str | None) -> str:
    """Returns a human-readable show date from a YYYY-MM-DD string."""
    if not iso_date:
        return "Por confirmar"
    try:
        d = date.fromisoformat(iso_date)
        return d.strftime("%d/%m/%Y")
    except Exception:
        return iso_date


class EmailUnavailable(Exception):
    """El correo no salió, pero puede salir más tarde: proveedor caído o cupo agotado."""


class EmailRejected(Exception):
    """Este correo nunca va a salir, por ejemplo porque la dirección no existe."""


def _is_final(error: aiosmtplib.SMTPRecipientsRefused | aiosmtplib.SMTPDataError) -> bool:
    """4xx es temporal. 5.4.5 es el cupo diario de Gmail, que se renueva."""
    reasons = error.recipients if isinstance(error, aiosmtplib.SMTPRecipientsRefused) else [error]
    return all(reason.code >= 500 and "5.4.5" not in str(reason.message) for reason in reasons)


def _qr_png(data: str) -> bytes:
    """El QR de una boleta, hecho aquí: el código con el que se entra a la sala no sale a ningún servicio externo."""
    buffer = io.BytesIO()
    segno.make(data, error="m", micro=False).save(buffer, kind="png", scale=8, border=2)
    return buffer.getvalue()


def _build_message(subject: str, html_content: str, to_email: str, images: dict[str, bytes]) -> MIMEMultipart:
    """
    Las imágenes van adjuntas y el HTML las nombra con cid:. Gmail y Outlook no muestran imágenes en data:,
    y un enlace a otro servidor le entregaría el contenido a un tercero.
    """
    msg = MIMEMultipart("related")
    msg["From"] = f'"CinemaPlus" <{settings.EMAIL_USER}>'
    msg["To"] = to_email
    msg["Subject"] = subject
    # Siempre el mismo para el mismo correo: si saliera dos veces, el buzón puede reconocerlo.
    msg["Message-ID"] = f"<{hashlib.sha256((to_email + html_content).encode()).hexdigest()}@{settings.EMAIL_USER.split('@')[-1]}>"
    msg.attach(MIMEText(html_content, "html", "utf-8"))
    for cid, png in images.items():
        image = MIMEImage(png, "png")
        image["Content-ID"] = f"<{cid}>"
        image.add_header("Content-Disposition", "inline", filename=f"{cid.split('@')[0]}.png")
        msg.attach(image)
    return msg


async def _send_raw_email(subject: str, html_content: str, to_email: str, images: dict[str, bytes] | None = None) -> None:
    """Handles both port 465 (SSL) and 587 (STARTTLS)."""
    if not settings.EMAIL_USER or not settings.EMAIL_APP_PASSWORD:
        logger.info("SIMULATED EMAIL → Subject: %s", subject)
        return

    msg = _build_message(subject, html_content, to_email, images or {})

    try:
        async with asyncio.timeout(45), aiosmtplib.SMTP(
            hostname=settings.EMAIL_HOST,
            port=settings.EMAIL_PORT,
            use_tls=settings.EMAIL_PORT == 465,
            start_tls=settings.EMAIL_PORT != 465,
        ) as smtp:
            await smtp.login(settings.EMAIL_USER, settings.EMAIL_APP_PASSWORD)
            await smtp.send_message(msg)
    except (aiosmtplib.SMTPRecipientsRefused, aiosmtplib.SMTPDataError) as e:
        raise (EmailRejected if _is_final(e) else EmailUnavailable)(str(e)) from e
    except (aiosmtplib.SMTPException, OSError) as e:
        raise EmailUnavailable(str(e)) from e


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
    await _send_raw_email(subject, html, event["user_email"])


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
    await _send_raw_email(subject, html, event["user_email"])


async def send_purchase_confirmation(event: dict) -> None:
    """
    Send purchase confirmation email from a payment.success Kafka event dict.

    Expected event keys from the active microservice flow:
        order_id, user_email, customer_name,
        movie_title, movie_genre, movie_duration, movie_rating,
        quantity, total_amount, transaction_id, payment_last_four,
        purchase_created_at, tickets [{code, seat, status}]
    """
    purchase_date, purchase_time = _format_datetime(
        event.get("purchase_created_at", "")
    )
    # Cada boleta lleva su QR adjunto; el cid usa la posición, no el código, para que el mensaje no pueda alterarlo.
    tickets = [{**t, "qr_cid": f"qr{i}@cinemaplus"} for i, t in enumerate(event.get("tickets", []))]
    images = {t["qr_cid"]: _qr_png(str(t.get("code", ""))) for t in tickets}

    logger.info(
        "Building purchase confirmation email | order_id=%s | tickets_count=%d | tickets=%s",
        event.get("order_id"),
        len(tickets),
        [t.get("code") for t in tickets],
    )

    template_data = {
        "customer_name": event.get("customer_name", "Cliente"),
        "movie_title": event.get("movie_title", "N/A"),
        "movie_genre": event.get("movie_genre", "N/A"),
        "movie_duration": event.get("movie_duration", "N/A"),
        "movie_rating": event.get("movie_rating", "N/A"),
        # Showtime fields — come from booking-service event_context
        "theater_name": event.get("theater_name") or "Por confirmar",
        "theater_location": event.get("theater_location") or "Por confirmar",
        "show_date": _format_show_date(event.get("show_date")),
        "show_time": event.get("show_time") or "Por confirmar",
        "show_format": event.get("show_format") or "2D",
        # Purchase details
        "purchase_id": event.get("order_id"),
        "purchase_date": purchase_date,
        "purchase_time": purchase_time,
        "quantity": event.get("quantity"),
        "total_amount": _format_currency(event.get("total_amount", 0)),
        "status": "CONFIRMADO",
        "tickets": tickets,
        "payment_last_four": event.get("payment_last_four", "****"),
        "transaction_id": event.get("transaction_id", "N/A"),
        "support_email": settings.SUPPORT_EMAIL,
        "year": datetime.now(_BOGOTA_TZ).year,
        "purchases_url": f"{settings.FRONTEND_URL}/profile/purchases",
    }

    template = _template_env.get_template("purchase_confirmation.html")
    html = template.render(**template_data)

    subject = f"Confirmación de Compra #{event.get('order_id')} - CinemaPlus"
    await _send_raw_email(subject, html, event["user_email"], images)
