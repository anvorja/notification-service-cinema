"""El flujo de compra confirmada en el dominio, sin Kafka, Redis ni servidor de correo (puerto con un doble)."""
import asyncio
from datetime import UTC, date, datetime

import pytest

from notification.domain.model.errors import MailUnavailable
from notification.domain.usecase.notify_purchase import NotifyPurchaseUseCase
from notification.infrastructure.entry_points.purchase_events import purchase_from_event
from tests.conftest import COMPRA


class Buzon:
    """Doble del puerto Mailer: guarda lo que se iba a enviar, o falla con lo que se le diga."""
    def __init__(self, falla: Exception | None = None):
        self.enviadas, self.falla = [], falla

    async def send_purchase_confirmation(self, purchase):
        if self.falla:
            raise self.falla
        self.enviadas.append(purchase)


def test_el_evento_se_traduce_al_dominio():
    compra = purchase_from_event(COMPRA)
    assert (compra.order_id, compra.email, compra.customer_name) == (41, "ana@cinemaplus.co", "Ana")
    assert (compra.movie.title, compra.movie.duration_minutes) == ("Dune", 155)
    assert (compra.show.theater_name, compra.show.day, compra.show.time) == ("Unicentro", date(2026, 12, 6), "18:10")
    assert compra.purchased_at == datetime(2026, 12, 5, 1, 30, tzinfo=UTC)
    assert [(t.code, t.seat) for t in compra.tickets] == [("CINE-AAA111", "K5"), ("CINE-BBB222", "K6")]


def test_lo_opcional_que_falta_o_viene_roto_queda_vacio():
    """El correo sale igual: el adaptador muestra «Por confirmar» o «N/A»."""
    evento = {k: v for k, v in COMPRA.items() if not k.startswith(("theater", "show", "movie_g", "movie_d", "movie_r"))}
    compra = purchase_from_event(evento | {"purchase_created_at": "ayer", "transaction_id": None})
    assert compra.show.day is None and compra.show.theater_name is None and compra.movie.genre is None
    assert compra.purchased_at is None and compra.transaction_id is None


def test_avisa_la_compra_al_buzon():
    buzon = Buzon()
    asyncio.run(NotifyPurchaseUseCase(buzon).notify(purchase_from_event(COMPRA)))
    assert [c.order_id for c in buzon.enviadas] == [41]


def test_si_el_correo_no_esta_disponible_el_error_llega_a_quien_reintenta():
    with pytest.raises(MailUnavailable):
        asyncio.run(NotifyPurchaseUseCase(Buzon(MailUnavailable("Gmail no responde"))).notify(purchase_from_event(COMPRA)))
