"""El flujo de reembolso en el dominio, sin Kafka, Redis ni servidor de correo (puerto con un doble)."""
import asyncio
from datetime import UTC, datetime

import pytest

from notification.domain.model.errors import MailRejected
from notification.domain.usecase.notify_refund import NotifyRefundUseCase
from notification.infrastructure.entry_points.refund_events import refund_from_event

REEMBOLSO = {"order_id": 41, "user_id": 3, "user_email": "ana@cinemaplus.co", "customer_name": "Ana", "movie_id": 12,
             "movie_title": "Dune", "quantity": 2, "total_amount": 45700, "transaction_id": "wompi-123",
             "cancelled_at": "2026-12-05T22:30:00+00:00", "showtime_id": 7}


class Buzon:
    """Doble del puerto Mailer."""
    def __init__(self, falla: Exception | None = None):
        self.enviados, self.falla = [], falla

    async def send_refund_confirmation(self, refund):
        if self.falla:
            raise self.falla
        self.enviados.append(refund)


def test_el_evento_se_traduce_al_dominio():
    reembolso = refund_from_event(REEMBOLSO)
    assert (reembolso.order_id, reembolso.email, reembolso.quantity, reembolso.total_amount) == (41, "ana@cinemaplus.co", 2, 45700)
    assert (reembolso.customer_name, reembolso.movie_title, reembolso.transaction_id) == ("Ana", "Dune", "wompi-123")
    assert reembolso.cancelled_at == datetime(2026, 12, 5, 22, 30, tzinfo=UTC)


def test_solo_lo_obligatorio():
    minimo = {k: REEMBOLSO[k] for k in ("order_id", "user_id", "user_email", "movie_id", "quantity", "total_amount")}
    reembolso = refund_from_event(minimo)
    assert reembolso.customer_name is reembolso.movie_title is reembolso.cancelled_at is None


def test_avisa_el_reembolso_al_buzon():
    buzon = Buzon()
    asyncio.run(NotifyRefundUseCase(buzon).notify(refund_from_event(REEMBOLSO)))
    assert [r.order_id for r in buzon.enviados] == [41]


def test_una_direccion_rechazada_llega_a_quien_decide_apartarlo():
    with pytest.raises(MailRejected):
        asyncio.run(NotifyRefundUseCase(Buzon(MailRejected("550 no existe"))).notify(refund_from_event(REEMBOLSO)))
