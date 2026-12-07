"""Qué dice cada correo y cómo se clasifica un error del servidor de correo."""
import asyncio
import re
from types import SimpleNamespace

import aiosmtplib
import pytest

from notification.app_service.container import order_refunded, purchase_confirmed
from notification.app_service.settings import settings
from notification.domain.model.errors import MailRejected, MailUnavailable
from notification.infrastructure.driven_adapters import smtp_mailer
from notification.services import email_service
from tests.conftest import COMPRA


def reembolsar(evento):
    """El flujo de reembolso completo: evento ya validado → dominio → caso de uso → adaptador SMTP."""
    asyncio.run(order_refunded(evento))


def comprar(evento):
    """El flujo de compra completo: evento ya validado → dominio → caso de uso → adaptador SMTP."""
    asyncio.run(purchase_confirmed(evento))


@pytest.fixture
def smtp(monkeypatch):
    """Servidor de correo simulado. smtp.error: lo que lanza al enviar."""
    estado = SimpleNamespace(error=None, mensajes=[])

    class SMTP:
        def __init__(self, **kw):
            estado.conexion = kw

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def login(self, user, password):
            pass

        async def send_message(self, msg):
            if estado.error:
                raise estado.error
            estado.mensajes.append(msg)

    monkeypatch.setattr(smtp_mailer.aiosmtplib, "SMTP", SMTP)
    monkeypatch.setattr(settings, "EMAIL_USER", "boletas@cinemaplus.co")
    monkeypatch.setattr(settings, "EMAIL_APP_PASSWORD", "clave-de-pruebas")
    return estado


def html(msg):
    return msg.get_payload()[0].get_payload(decode=True).decode()


def test_confirmacion_de_compra(smtp):
    comprar(COMPRA)
    [msg] = smtp.mensajes
    assert msg["To"] == "ana@cinemaplus.co" and msg["Subject"] == "Confirmación de Compra #41 - CinemaPlus"
    cuerpo = html(msg)
    assert "$45.700 COP" in cuerpo and "CINE-AAA111" in cuerpo and "CINE-BBB222" in cuerpo
    assert "06/12/2026" in cuerpo and "Unicentro" in cuerpo and "4242" in cuerpo
    # 01:30 UTC del 5 de diciembre son las 20:30 del 4 en Bogotá.
    assert "04/12/2026" in cuerpo and "20:30" in cuerpo


def test_compra_sin_funcion_dice_por_confirmar(smtp):
    evento = {k: v for k, v in COMPRA.items() if k not in ("theater_name", "show_date", "show_time")}
    comprar(evento)
    assert html(smtp.mensajes[0]).count("Por confirmar") >= 3


def test_los_datos_del_cliente_no_inyectan_html(smtp):
    comprar(COMPRA | {"customer_name": "<script>x()</script>"})
    cuerpo = html(smtp.mensajes[0])
    assert "<script>x()" not in cuerpo and "&lt;script&gt;" in cuerpo


def test_reembolso(smtp):
    reembolsar({
        "order_id": 41, "user_id": 3, "user_email": "ana@cinemaplus.co", "movie_id": 12, "movie_title": "Dune",
        "quantity": 2, "total_amount": 45700, "transaction_id": "wompi-123", "cancelled_at": "2026-12-05T15:00:00Z",
    })
    cuerpo = html(smtp.mensajes[0])
    assert smtp.mensajes[0]["Subject"] == "Reembolso Procesado #41 - CinemaPlus"
    assert "$45.700 COP" in cuerpo and "05/12/2026" in cuerpo


def test_restablecer_contrasena_lleva_el_enlace(smtp):
    asyncio.run(email_service.send_password_reset_email(
        {"user_email": "ana@cinemaplus.co", "customer_name": "Ana", "reset_token": "tok-123"},
    ))
    assert "https://cinema.pruebas/reset-password?token=tok-123" in html(smtp.mensajes[0])


def test_el_mismo_correo_lleva_el_mismo_message_id(smtp):
    # Si saliera dos veces, el buzón puede reconocerlo como repetido.
    for _ in range(2):
        comprar(COMPRA)
    a, b = smtp.mensajes
    assert a["Message-ID"] == b["Message-ID"] and re.fullmatch(r"<[0-9a-f]{64}@cinemaplus\.co>", a["Message-ID"])


def test_puerto_465_usa_tls_y_587_starttls(smtp, monkeypatch):
    asyncio.run(email_service.send_password_reset_email({"user_email": "a@cinemaplus.co", "reset_token": "t"}))
    assert (smtp.conexion["use_tls"], smtp.conexion["start_tls"]) == (True, False)
    monkeypatch.setattr(settings, "EMAIL_PORT", 587)
    asyncio.run(email_service.send_password_reset_email({"user_email": "a@cinemaplus.co", "reset_token": "t"}))
    assert (smtp.conexion["use_tls"], smtp.conexion["start_tls"]) == (False, True)


@pytest.mark.parametrize(("error", "esperado"), [
    (aiosmtplib.SMTPRecipientsRefused([aiosmtplib.SMTPRecipientRefused(550, "5.1.1 no existe", "x@y.co")]),
     MailRejected),
    (aiosmtplib.SMTPRecipientsRefused([aiosmtplib.SMTPRecipientRefused(450, "4.2.1 intente luego", "x@y.co")]),
     MailUnavailable),
    (aiosmtplib.SMTPDataError(550, "5.4.5 Daily sending quota exceeded"), MailUnavailable),
    (aiosmtplib.SMTPServerDisconnected("se cayó"), MailUnavailable),
    (OSError("sin red"), MailUnavailable),
])
def test_cada_error_del_servidor_se_clasifica(smtp, error, esperado):
    smtp.error = error
    with pytest.raises(esperado):
        comprar(COMPRA)


def test_sin_credenciales_no_envia_nada(smtp, monkeypatch):
    monkeypatch.setattr(settings, "EMAIL_USER", "")
    comprar(COMPRA)
    assert smtp.mensajes == []


def test_el_qr_va_dentro_del_correo_y_no_sale_a_otro_servidor(smtp):
    comprar(COMPRA)
    [msg] = smtp.mensajes
    cuerpo = html(msg)
    assert "qrserver" not in cuerpo and "http" not in re.findall(r'<img[^>]*src="([^"]+)"', cuerpo)[0]
    imagenes = {p["Content-ID"]: p.get_payload(decode=True) for p in msg.get_payload()[1:]}
    assert set(imagenes) == {"<qr0@cinemaplus>", "<qr1@cinemaplus>"}
    assert 'src="cid:qr0@cinemaplus"' in cuerpo and 'src="cid:qr1@cinemaplus"' in cuerpo
    # Cada imagen es el QR del código de su boleta, en el mismo orden.
    assert imagenes["<qr0@cinemaplus>"] == smtp_mailer.qr_png("CINE-AAA111")
    assert imagenes["<qr1@cinemaplus>"] == smtp_mailer.qr_png("CINE-BBB222")
    assert imagenes["<qr0@cinemaplus>"].startswith(b"\x89PNG")



def test_firma_cinemaplus_y_boton_a_mis_compras(smtp):
    from datetime import datetime
    comprar(COMPRA)
    cuerpo = html(smtp.mensajes[0])
    assert "Cinema Tickets" not in cuerpo and "CinemaPlus" in cuerpo
    assert 'href="https://cinema.pruebas/profile/purchases"' in cuerpo
    assert f"© {datetime.now().year} CinemaPlus" in cuerpo
    assert 'href="#"' not in cuerpo  # ningún enlace a ninguna parte


def test_reembolso_y_contrasena_firman_cinemaplus(smtp):
    reembolsar({"order_id": 41, "user_id": 3, "user_email": "a@cinemaplus.co", "movie_id": 12, "quantity": 1,
                "total_amount": 1})
    asyncio.run(email_service.send_password_reset_email({"user_email": "a@cinemaplus.co", "reset_token": "t"}))
    for msg in smtp.mensajes:
        assert "Cinema Tickets" not in html(msg) and "CinemaPlus" in html(msg)


@pytest.mark.parametrize(("monto", "texto"), [(45700, "$45.700 COP"), (1250000, "$1.250.000 COP"), (900, "$900 COP"), (0, "$0 COP")])
def test_montos_con_punto_de_miles(monto, texto):
    assert smtp_mailer.format_currency(monto) == texto


def test_un_dato_de_la_pelicula_en_null_dice_na_y_no_none(smtp):
    """Antes el correo decía «None» si booking mandaba el campo en null; ahora, como si no viniera: «N/A»."""
    comprar(COMPRA | {"movie_genre": None, "movie_duration": None, "movie_rating": None, "transaction_id": None})
    cuerpo = html(smtp.mensajes[0])
    assert "None" not in cuerpo and cuerpo.count("N/A") >= 4


def test_reembolso_sin_nombre_ni_transaccion(smtp):
    """Sin nombre dice «Cliente»; con la transacción en null, «N/A» (antes decía «None»)."""
    reembolsar({"order_id": 41, "user_id": 3, "user_email": "a@cinemaplus.co", "movie_id": 12, "quantity": 1,
                "total_amount": 1, "transaction_id": None})
    cuerpo = html(smtp.mensajes[0])
    assert "Cliente" in cuerpo and "None" not in cuerpo
