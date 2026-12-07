"""El correo se envía dentro de la traza de la compra, y si se aparta en la cola de errores, la sigue."""
from notification.core import telemetry
from notification.kafka import consumer
from tests.conftest import COMPRA, Mensaje, correr

TRACE_ID = "4bf92f3577b34da6a3ce929d0e0e4736"
HEADERS = (("traceparent", f"00-{TRACE_ID}-00f067aa0ba902b7-01".encode()),)


def test_el_correo_se_envia_dentro_de_la_traza_de_la_compra(monkeypatch):
    vistos = []

    async def enviar(payload):
        vistos.append(telemetry.current_trace_id())
    monkeypatch.setitem(consumer._SENDERS, "purchase.confirmed", enviar)

    assert correr(lambda: consumer._deliver(Mensaje("purchase.confirmed", COMPRA, headers=HEADERS))) == 0

    assert vistos == [TRACE_ID]


def test_la_cola_de_errores_sigue_la_traza(monkeypatch):
    enviados = []

    class Producer:
        def __init__(self, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

        async def send_and_wait(self, topic, value, headers=None):
            enviados.append((topic, dict(headers or [])))
    monkeypatch.setattr(consumer, "AIOKafkaProducer", Producer)
    monkeypatch.setattr(consumer, "_connection", lambda: {})

    correr(lambda: consumer._deliver(Mensaje("purchase.confirmed", b"no es json", headers=HEADERS)))

    [(topic, headers)] = enviados
    assert topic == "purchase.confirmed.dlq" and TRACE_ID in headers["traceparent"].decode()


def test_instrumentar_la_app_no_deja_errores_en_el_log(caplog):
    """notification no llama por HTTP a nadie: instrumentar httpx (que no tiene) dejaba un error al arrancar."""
    from fastapi import FastAPI
    with caplog.at_level("ERROR"):
        telemetry.setup(FastAPI(), "notification-service")
    assert [r.getMessage() for r in caplog.records if r.levelname == "ERROR"] == []
