"""
Las pruebas usan un Redis desechable, que se vacía en cada prueba. Se fija aquí, encima de cualquier variable o .env,
para no tocar nunca el de desarrollo. El servidor de correo y Kafka se simulan: nunca sale un correo de verdad.
"""
import asyncio
import json
import os

os.environ["REDIS_URL"] = os.environ.get("TEST_REDIS_URL", "redis://localhost:6379/15")
os.environ["KAFKA_BOOTSTRAP_SERVERS"] = ""
# Sin credenciales: si algo se escapara al simulador, solo se registra en el log.
os.environ["EMAIL_USER"] = ""
os.environ["EMAIL_APP_PASSWORD"] = ""
os.environ["FRONTEND_URL"] = "https://cinema.pruebas"
os.environ["SUPPORT_EMAIL"] = "soporte@cinemaplus.co"

import pytest  # noqa: E402
import redis  # noqa: E402
from redis.asyncio import Redis  # noqa: E402

from notification.app_service import container  # noqa: E402

REDIS_URL = os.environ["REDIS_URL"]

COMPRA = {
    "order_id": 41, "user_id": 3, "user_email": "ana@cinemaplus.co", "customer_name": "Ana", "movie_id": 12,
    "movie_title": "Dune",
    "movie_genre": "Ciencia ficción", "movie_duration": 155, "movie_rating": "PG-13", "quantity": 2,
    "total_amount": 45700, "transaction_id": "wompi-123", "payment_last_four": "4242",
    "purchase_created_at": "2026-12-05T01:30:00+00:00", "theater_name": "Unicentro", "theater_location": "Cali",
    "show_date": "2026-12-06", "show_time": "18:10", "show_format": "2D Doblada",
    "tickets": [{"code": "CINE-AAA111", "seat": "K5", "status": "ACTIVE"}, {"code": "CINE-BBB222", "seat": "K6", "status": "ACTIVE"}],
}


@pytest.fixture(autouse=True)
def _limpio():
    redis.from_url(REDIS_URL).flushdb()


def correr(coro_fn, con_redis=True):
    """Corre la corrutina con un cliente de Redis propio de ese bucle (o sin Redis)."""
    sent = container.sent_mails

    async def principal():
        sent.redis = Redis.from_url(REDIS_URL, decode_responses=True) if con_redis else None
        try:
            return await coro_fn()
        finally:
            if sent.redis is not None:
                await sent.redis.aclose()
            sent.redis = None
    return asyncio.run(principal())


class Mensaje:
    """Como un ConsumerRecord de aiokafka: headers es una tupla de (nombre, bytes)."""
    def __init__(self, topic, payload, offset=0, headers=()):
        self.topic = topic
        self.offset = offset
        self.headers = headers
        self.value = payload if isinstance(payload, bytes) else json.dumps(payload).encode()


@pytest.fixture
def buzon(monkeypatch):
    """Reemplaza el envío: guarda lo que se iba a enviar. buzon.fallo hace que el próximo envío lance esa excepción."""
    class Buzon:
        enviados: list[tuple[str, dict]] = []
        fallos: list[Exception] = []
        apartados: list[tuple[str, Exception]] = []
        apartar_falla = False

    def remitente(topic):
        async def enviar(evento):
            if Buzon.fallos:
                raise Buzon.fallos.pop(0)
            Buzon.enviados.append((topic, evento))
        return enviar

    class ColaDeErrores:
        async def set_aside(self, notice, error):
            if Buzon.apartar_falla:
                raise ConnectionError("Kafka caído")
            Buzon.apartados.append((notice.kind, error))

    consumer = container.consumer
    monkeypatch.setattr(consumer, "handlers", {t: remitente(t) for t in consumer.handlers})
    monkeypatch.setattr(container.deliver_notice, "_dead_letters", ColaDeErrores())
    return Buzon
