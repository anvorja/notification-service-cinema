"""
Adaptador del puerto Mailer: arma el correo con las plantillas Jinja2 (src/notification/templates) y lo envía por SMTP
con aiosmtplib. Traduce los errores del servidor a los del dominio: MailUnavailable (reintentable) o MailRejected.
"""
import asyncio
import hashlib
import io
import logging
from datetime import UTC, datetime
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path
from typing import Protocol
from zoneinfo import ZoneInfo

import aiosmtplib
import segno
from jinja2 import Environment, FileSystemLoader, select_autoescape

from notification.domain.model.errors import MailRejected, MailUnavailable
from notification.domain.model.password_reset import PasswordReset
from notification.domain.model.purchase import PurchaseConfirmation
from notification.domain.model.refund import RefundConfirmation

logger = logging.getLogger(__name__)

BOGOTA = ZoneInfo("America/Bogota")
TEMPLATES = Path(__file__).resolve().parents[2] / "templates"
templates = Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "xml"]))


class MailConfig(Protocol):
    """Lo que el adaptador necesita de la configuración. Se lee en cada envío: cambiarla no exige rearmarlo."""
    EMAIL_HOST: str
    EMAIL_PORT: int
    EMAIL_USER: str
    EMAIL_APP_PASSWORD: str
    SUPPORT_EMAIL: str
    FRONTEND_URL: str


def format_currency(amount: float) -> str:
    """Como se escribe en Colombia: punto para los miles ($45.700 COP)."""
    return f"${amount:,.0f} COP".replace(",", ".")


def bogota_date_and_time(moment: datetime | None) -> tuple[str, str]:
    """Fecha y hora en Bogotá. Sin zona, se toma como UTC."""
    if moment is None:
        return "N/A", "N/A"
    local = (moment if moment.tzinfo else moment.replace(tzinfo=UTC)).astimezone(BOGOTA)
    return local.strftime("%d/%m/%Y"), local.strftime("%H:%M")


def qr_png(data: str) -> bytes:
    """El QR de una boleta, hecho aquí: el código con el que se entra a la sala no sale a ningún servicio externo."""
    buffer = io.BytesIO()
    segno.make(data, error="m", micro=False).save(buffer, kind="png", scale=8, border=2)
    return buffer.getvalue()


def _is_final(error: aiosmtplib.SMTPRecipientsRefused | aiosmtplib.SMTPDataError) -> bool:
    """4xx es temporal. 5.4.5 es el cupo diario de Gmail, que se renueva."""
    reasons = error.recipients if isinstance(error, aiosmtplib.SMTPRecipientsRefused) else [error]
    return all(reason.code >= 500 and "5.4.5" not in str(reason.message) for reason in reasons)


def _build_message(sender: str, subject: str, html: str, to: str, images: dict[str, bytes]) -> MIMEMultipart:
    """
    Las imágenes van adjuntas y el HTML las nombra con cid:. Gmail y Outlook no muestran imágenes en data:,
    y un enlace a otro servidor le entregaría el contenido a un tercero.
    """
    msg = MIMEMultipart("related")
    msg["From"] = f'"CinemaPlus" <{sender}>'
    msg["To"] = to
    msg["Subject"] = subject
    # Siempre el mismo para el mismo correo: si saliera dos veces, el buzón puede reconocerlo.
    msg["Message-ID"] = f"<{hashlib.sha256((to + html).encode()).hexdigest()}@{sender.split('@')[-1]}>"
    msg.attach(MIMEText(html, "html", "utf-8"))
    for cid, png in images.items():
        image = MIMEImage(png, "png")
        image["Content-ID"] = f"<{cid}>"
        image.add_header("Content-Disposition", "inline", filename=f"{cid.split('@')[0]}.png")
        msg.attach(image)
    return msg


class SmtpMailer:
    def __init__(self, config: MailConfig) -> None:
        self._config = config

    async def send(self, subject: str, html: str, to: str, images: dict[str, bytes] | None = None) -> None:
        """Puerto 465 con TLS directo; cualquier otro, con STARTTLS. Sin credenciales solo se registra (desarrollo)."""
        config = self._config
        if not config.EMAIL_USER or not config.EMAIL_APP_PASSWORD:
            logger.info("SIMULATED EMAIL → Subject: %s", subject)
            return
        msg = _build_message(config.EMAIL_USER, subject, html, to, images or {})
        try:
            async with asyncio.timeout(45), aiosmtplib.SMTP(
                hostname=config.EMAIL_HOST,
                port=config.EMAIL_PORT,
                use_tls=config.EMAIL_PORT == 465,
                start_tls=config.EMAIL_PORT != 465,
            ) as smtp:
                await smtp.login(config.EMAIL_USER, config.EMAIL_APP_PASSWORD)
                await smtp.send_message(msg)
        except (aiosmtplib.SMTPRecipientsRefused, aiosmtplib.SMTPDataError) as e:
            raise (MailRejected if _is_final(e) else MailUnavailable)(str(e)) from e
        except (aiosmtplib.SMTPException, OSError) as e:
            raise MailUnavailable(str(e)) from e

    async def send_purchase_confirmation(self, purchase: PurchaseConfirmation) -> None:
        # Cada boleta lleva su QR adjunto; el cid usa la posición, no el código, para que el mensaje no pueda alterarlo.
        tickets = [{"code": t.code, "seat": t.seat, "status": t.status, "qr_cid": f"qr{i}@cinemaplus"}
                   for i, t in enumerate(purchase.tickets)]
        images = {t["qr_cid"]: qr_png(t["code"]) for t in tickets}
        purchase_date, purchase_time = bogota_date_and_time(purchase.purchased_at)
        movie, show = purchase.movie, purchase.show
        html = templates.get_template("purchase_confirmation.html").render(
            customer_name=purchase.customer_name,
            movie_title=movie.title,
            movie_genre=movie.genre or "N/A",
            movie_duration="N/A" if movie.duration_minutes is None else movie.duration_minutes,
            movie_rating=movie.rating or "N/A",
            theater_name=show.theater_name or "Por confirmar",
            theater_location=show.theater_location or "Por confirmar",
            show_date=show.day.strftime("%d/%m/%Y") if show.day else "Por confirmar",
            show_time=show.time or "Por confirmar",
            show_format=show.format or "2D",
            purchase_id=purchase.order_id,
            purchase_date=purchase_date,
            purchase_time=purchase_time,
            quantity=purchase.quantity,
            total_amount=format_currency(purchase.total_amount),
            status="CONFIRMADO",
            tickets=tickets,
            payment_last_four=purchase.payment_last_four,
            transaction_id=purchase.transaction_id or "N/A",
            support_email=self._config.SUPPORT_EMAIL,
            year=datetime.now(BOGOTA).year,
            purchases_url=f"{self._config.FRONTEND_URL}/profile/purchases",
        )
        await self.send(f"Confirmación de Compra #{purchase.order_id} - CinemaPlus", html, purchase.email, images)

    async def send_refund_confirmation(self, refund: RefundConfirmation) -> None:
        cancel_date, _ = bogota_date_and_time(refund.cancelled_at)
        if refund.cancelled_at is None:
            cancel_date = datetime.now().strftime("%d/%m/%Y")
        html = templates.get_template("refund_confirmation.html").render(
            customer_name="Cliente" if refund.customer_name is None else refund.customer_name,
            order_id=refund.order_id,
            movie_title="N/A" if refund.movie_title is None else refund.movie_title,
            quantity=refund.quantity,
            total_amount=format_currency(refund.total_amount),
            transaction_id=refund.transaction_id or "N/A",
            refund_id="N/A",  # booking no lo manda: no está en el schema de order.refunded
            cancel_date=cancel_date,
            support_email=self._config.SUPPORT_EMAIL,
            year=datetime.now(BOGOTA).year,
        )
        await self.send(f"Reembolso Procesado #{refund.order_id} - CinemaPlus", html, refund.email)

    async def send_password_reset(self, reset: PasswordReset) -> None:
        html = templates.get_template("password_reset.html").render(
            customer_name=reset.customer_name,
            reset_link=f"{self._config.FRONTEND_URL}/reset-password?token={reset.token}",
            support_email=self._config.SUPPORT_EMAIL,
            year=datetime.now(BOGOTA).year,
        )
        await self.send("Restablece tu contraseña - CinemaPlus", html, reset.email)
