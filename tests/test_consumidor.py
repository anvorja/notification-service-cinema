"""El ciclo del consumidor sin Kafka real: lotes, confirmaciones, reinicios y la salud que ve el orquestador."""
import asyncio

import pytest
from aiokafka.errors import CommitFailedError, KafkaConnectionError

from notification.kafka import consumer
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


def entregas(monkeypatch, esperas):
    """Simula _deliver: cada offset espera lo indicado (0 = enviado)."""
    async def entregar(msg):
        return esperas.get(msg.offset, 0)
    monkeypatch.setattr(consumer, "_deliver", entregar)


def test_un_correo_que_falla_deja_la_particion_en_ese_mensaje(monkeypatch):
    entregas(monkeypatch, {1: consumer._RETRY_DELAY_SECONDS})
    lote = {"p0": [Mensaje("purchase.confirmed", {}, offset=o) for o in (0, 1, 2)]}
    falso = ConsumidorFalso(particiones={"p0"})

    espera = asyncio.run(consumer._deliver_batch(falso, lote))

    assert espera == consumer._RETRY_DELAY_SECONDS
    assert falso.vuelve_a == [("p0", 1)]


def test_una_particion_que_ya_no_es_suya_no_se_mueve(monkeypatch):
    entregas(monkeypatch, {0: consumer._RETRY_DELAY_SECONDS})
    falso = ConsumidorFalso(particiones=set())

    asyncio.run(consumer._deliver_batch(falso, {"p0": [Mensaje("purchase.confirmed", {}, offset=0)]}))

    assert falso.vuelve_a == []


def test_una_confirmacion_rechazada_no_tumba_el_consumidor():
    asyncio.run(consumer._commit(ConsumidorFalso(fallar_commit=True)))


def test_el_consumidor_confirma_cada_lote_y_se_detiene_al_cancelar(monkeypatch):
    entregas(monkeypatch, {})
    falso = ConsumidorFalso(lotes=[{"p0": [Mensaje("purchase.confirmed", {}, offset=0)]}], particiones={"p0"})
    monkeypatch.setattr(consumer, "AIOKafkaConsumer", lambda *_a, **_k: falso)

    with pytest.raises(asyncio.CancelledError):
        asyncio.run(consumer._run_consumer("grupo", ["purchase.confirmed"]))

    assert falso.commits == 2  # el punto de partida y el lote
    assert falso.detenido


def test_si_el_consumidor_cae_se_reinicia(monkeypatch):
    caidas = [RuntimeError("fallo"), KafkaConnectionError()]
    llamadas = []

    async def correr(_grupo, _temas):
        llamadas.append(1)
        if caidas:
            raise caidas.pop(0)

    monkeypatch.setattr(consumer.settings, "KAFKA_BOOTSTRAP_SERVERS", "kafka:9092")
    monkeypatch.setattr(consumer, "_RESTART_DELAY_SECONDS", 0)
    monkeypatch.setattr(consumer, "_run_consumer", correr)

    asyncio.run(consumer._supervise("grupo", ["purchase.confirmed"]))

    assert len(llamadas) == 3


def test_sin_kafka_la_salud_dice_que_el_consumidor_esta_detenido():
    from notification.main import app, health, lifespan

    async def arrancar_y_preguntar():
        async with lifespan(app):
            await asyncio.sleep(0.05)  # el consumidor ve que no hay Kafka y termina
            return await health()

    assert asyncio.run(arrancar_y_preguntar()) == {"status": "degraded", "consumer": "stopped"}


def test_con_el_consumidor_vivo_la_salud_esta_bien(monkeypatch):
    from notification import main

    async def consumir_para_siempre():
        await asyncio.Event().wait()

    monkeypatch.setattr(main, "start_consumers", consumir_para_siempre)

    async def arrancar_y_preguntar():
        async with main.lifespan(main.app):
            await asyncio.sleep(0)
            return await main.health()

    assert asyncio.run(arrancar_y_preguntar()) == {"status": "healthy", "consumer": "running"}
