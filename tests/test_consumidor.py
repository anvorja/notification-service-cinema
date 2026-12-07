"""El ciclo del consumidor sin Kafka real: lotes, confirmaciones, reinicios y la salud que ve el orquestador."""
import asyncio

import pytest
from aiokafka.errors import CommitFailedError, KafkaConnectionError

from notification.app_service.settings import settings
from notification.infrastructure.entry_points.kafka.consumer import RETRY_SECONDS, EventConsumer
from tests.conftest import Mensaje


class ConsumidorFalso:
    """Lo que usa el servicio de AIOKafkaConsumer. Entrega los lotes dados y luego se detiene como al cancelar."""
    def __init__(self, lotes=(), particiones=(), fallar_commit=False):
        self.lotes = list(lotes)
        self.particiones = set(particiones)
        self.fallar_commit = fallar_commit
        self.vuelve_a = []
        self.commits = 0
        self.detenido = False

    async def start(self):
        pass

    def assignment(self):
        return self.particiones

    async def position(self, _particion):
        return 0

    async def commit(self):
        if self.fallar_commit:
            raise CommitFailedError("el grupo se reorganizó")
        self.commits += 1

    async def getmany(self, **_):
        if not self.lotes:
            raise asyncio.CancelledError
        return self.lotes.pop(0)

    def seek(self, particion, offset):
        self.vuelve_a.append((particion, offset))

    async def stop(self):
        self.detenido = True


def consumidor(monkeypatch, esperas=None, kafka=None) -> EventConsumer:
    """Un EventConsumer cuya entrega solo dice cuánto esperar por offset (0 = enviado), sin correo ni Redis."""
    c = EventConsumer(settings, deliver=None, handlers={}, kafka_consumer=kafka or (lambda *_a, **_k: None))

    async def entregar(msg):
        return (esperas or {}).get(msg.offset, 0)
    monkeypatch.setattr(c, "deliver", entregar)
    return c


def test_un_correo_que_falla_deja_la_particion_en_ese_mensaje(monkeypatch):
    c = consumidor(monkeypatch, {1: RETRY_SECONDS})
    lote = {"p0": [Mensaje("purchase.confirmed", {}, offset=o) for o in (0, 1, 2)]}
    falso = ConsumidorFalso(particiones={"p0"})

    espera = asyncio.run(c.deliver_batch(falso, lote))

    assert espera == RETRY_SECONDS
    assert falso.vuelve_a == [("p0", 1)]


def test_una_particion_que_ya_no_es_suya_no_se_mueve(monkeypatch):
    c = consumidor(monkeypatch, {0: RETRY_SECONDS})
    falso = ConsumidorFalso(particiones=set())

    asyncio.run(c.deliver_batch(falso, {"p0": [Mensaje("purchase.confirmed", {}, offset=0)]}))

    assert falso.vuelve_a == []


def test_una_confirmacion_rechazada_no_tumba_el_consumidor():
    asyncio.run(EventConsumer.commit(ConsumidorFalso(fallar_commit=True)))


def test_el_consumidor_confirma_cada_lote_y_se_detiene_al_cancelar(monkeypatch):
    falso = ConsumidorFalso(lotes=[{"p0": [Mensaje("purchase.confirmed", {}, offset=0)]}], particiones={"p0"})
    c = consumidor(monkeypatch, kafka=lambda *_a, **_k: falso)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(c.run("grupo", ["purchase.confirmed"]))

    assert falso.commits == 2  # el punto de partida y el lote
    assert falso.detenido


def test_si_el_consumidor_cae_se_reinicia(monkeypatch):
    caidas = [RuntimeError("fallo"), KafkaConnectionError()]
    llamadas = []

    async def correr(_grupo, _temas):
        llamadas.append(1)
        if caidas:
            raise caidas.pop(0)

    monkeypatch.setattr(settings, "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    c = consumidor(monkeypatch)
    c.restart_seconds = 0
    monkeypatch.setattr(c, "run", correr)

    asyncio.run(c.supervise("grupo", ["purchase.confirmed"]))

    assert len(llamadas) == 3


def test_sin_kafka_la_salud_dice_que_el_consumidor_esta_detenido():
    from notification.app_service.main import app, health, lifespan

    async def arrancar_y_preguntar():
        async with lifespan(app):
            await asyncio.sleep(0.05)  # el consumidor ve que no hay Kafka y termina
            return await health()

    assert asyncio.run(arrancar_y_preguntar()) == {"status": "degraded", "consumer": "stopped"}


def test_con_el_consumidor_vivo_la_salud_esta_bien(monkeypatch):
    from notification.app_service import main

    async def consumir_para_siempre():
        await asyncio.Event().wait()

    monkeypatch.setattr(main.consumer, "start", consumir_para_siempre)

    async def arrancar_y_preguntar():
        async with main.lifespan(main.app):
            await asyncio.sleep(0)
            return await main.health()

    assert asyncio.run(arrancar_y_preguntar()) == {"status": "healthy", "consumer": "running"}
