"""El flujo de contraseña en el dominio, sin Kafka, Redis ni servidor de correo (puerto con un doble)."""
import asyncio
import logging

from notification.domain.usecase.notify_password_reset import NotifyPasswordResetUseCase
from notification.infrastructure.entry_points.password_reset_events import password_reset_from_event

EVENTO = {"user_email": "ana@cinemaplus.co", "customer_name": "Ana", "reset_token": "secreto-que-abre-la-cuenta"}


class Buzon:
    """Doble del puerto Mailer."""
    def __init__(self):
        self.enviados = []

    async def send_password_reset(self, reset):
        self.enviados.append(reset)


def test_el_evento_se_traduce_al_dominio():
    reset = password_reset_from_event(EVENTO)
    assert (reset.email, reset.customer_name, reset.token) == ("ana@cinemaplus.co", "Ana", "secreto-que-abre-la-cuenta")


def test_avisa_al_buzon_sin_dejar_el_token_ni_el_correo_en_el_log(caplog):
    buzon = Buzon()
    with caplog.at_level(logging.DEBUG):
        asyncio.run(NotifyPasswordResetUseCase(buzon).notify(password_reset_from_event(EVENTO)))
    assert [r.email for r in buzon.enviados] == ["ana@cinemaplus.co"]
    assert "secreto" not in caplog.text and "ana@cinemaplus.co" not in caplog.text
    assert "secreto" not in repr(buzon.enviados[0])  # tampoco si alguien registra el objeto entero
