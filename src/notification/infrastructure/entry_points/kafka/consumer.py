"""
Punto de entrada de Kafka: lee los avisos, valida cada evento contra el schema de su topic y se lo pasa al caso de uso
de entrega con el manejador de ese evento. Lo arma app_service (container.py).
"""
import asyncio
import hashlib
import json
import logging
from collections.abc import Awaitable, Callable
from typing import Any, Protocol

from aiokafka import AIOKafkaConsumer
from aiokafka.errors import CommitFailedError, KafkaConnectionError

from notification.domain.model.delivery import Delivery, Notice
from notification.domain.usecase.deliver_notice import DeliverNoticeUseCase
from notification.infrastructure.entry_points.kafka.contracts import checked
from notification.infrastructure.helpers.kafka import KafkaConfig, connection
from notification.infrastructure.helpers.telemetry import consuming

logger = logging.getLogger(__name__)

Handler = Callable[[dict[str, Any]], Awaitable[None]]

RETRY_SECONDS = 15    # cuánto esperar si el correo o la cola de errores no respondieron
RESTART_SECONDS = 10  # cuánto esperar antes de reiniciar un consumidor que se cayó
_WAIT = {Delivery.DONE: 0, Delivery.BUSY: 1, Delivery.RETRY_LATER: RETRY_SECONDS}


class ConsumerConfig(KafkaConfig, Protocol):
    KAFKA_GROUP_ID: str
    EMAIL_CONCURRENCY: int


def notice_from(msg) -> Notice:
    """Un solo correo de cada tipo por compra, aunque el mensaje se publique dos veces."""
    try:
        order = json.loads(msg.value).get("order_id")
    except (ValueError, AttributeError):
        order = None
    reference = order or hashlib.sha256(msg.value or b"").hexdigest()
    return Notice(kind=msg.topic, reference=str(reference), payload=msg.value or b"")


class EventConsumer:
    def __init__(self, config: ConsumerConfig, deliver: DeliverNoticeUseCase, handlers: dict[str, Handler],
                 kafka_consumer=AIOKafkaConsumer) -> None:
        self._config = config
        self._use_case = deliver
        self.handlers = handlers
        self._kafka_consumer = kafka_consumer
        self.restart_seconds = RESTART_SECONDS

    @property
    def groups(self) -> dict[str, list[str]]:
        # Las contraseñas van aparte: en un estreno no esperan detrás de miles de confirmaciones.
        group = self._config.KAFKA_GROUP_ID
        return {group: ["purchase.confirmed", "order.refunded"], f"{group}-password": ["auth.password_reset_requested"]}

    async def start(self) -> None:
        await asyncio.gather(*(self.supervise(group, topics) for group, topics in self.groups.items()))

    async def deliver(self, msg) -> int:
        """Segundos que hay que esperar para reintentarlo. 0: no hay nada más que hacer."""
        with consuming(msg.topic, msg.headers):
            handler = self.handlers[msg.topic]
            delivery = await self._use_case.deliver(notice_from(msg), lambda: handler(checked(msg.topic, msg.value)))
            return _WAIT[delivery]

    async def deliver_batch(self, consumer, batch: dict) -> int:
        """Envía varios a la vez y deja cada partición en el primero que falló."""
        results = await asyncio.gather(*(asyncio.gather(*map(self.deliver, messages)) for messages in batch.values()))
        for (partition, messages), waits in zip(batch.items(), results, strict=True):
            failed = next((msg for msg, wait in zip(messages, waits, strict=True) if wait), None)
            if failed and partition in consumer.assignment():
                consumer.seek(partition, failed.offset)
        return max(map(max, results))

    @staticmethod
    async def commit(consumer) -> None:
        """Si el grupo se reorganizó mientras tanto, otra copia vuelve a leer el mensaje: no hay que reiniciar nada."""
        try:
            await consumer.commit()
        except CommitFailedError:
            logger.warning("El mensaje lo volverá a leer otra copia del servicio")

    async def run(self, group: str, topics: list[str]) -> None:
        """Un consumidor: conectar → consumir → detenerse."""
        consumer = self._kafka_consumer(
            *topics,
            **connection(self._config),
            group_id=group,
            retry_backoff_ms=1000,  # con Kafka caído, un intento por segundo y no cientos
            request_timeout_ms=15_000,  # un nodo que muere sin avisar no contesta nunca: no esperarlo 40 s
            metadata_max_age_ms=30_000,  # cada cuánto busca temas nuevos: con el valor de fábrica tardaba 5 minutos
            # Evita reenviar correos históricos cuando arranca un consumer sin offsets previos.
            auto_offset_reset="latest",
            enable_auto_commit=False,
        )
        await consumer.start()
        # Fija el punto de partida: sin él, un reinicio antes del primer mensaje se saltaría lo que llegó entretanto.
        for partition in consumer.assignment():
            await consumer.position(partition)
        await self.commit(consumer)
        logger.info("Notification consumer started | topics=%s | group=%s", topics, group)
        try:
            while True:
                batch = await consumer.getmany(timeout_ms=1000, max_records=self._config.EMAIL_CONCURRENCY)
                if batch:
                    wait = await self.deliver_batch(consumer, batch)
                    await self.commit(consumer)
                    await asyncio.sleep(wait)
        finally:
            await consumer.stop()
            logger.info("Notification consumer stopped")

    async def supervise(self, group: str, topics: list[str]) -> None:
        """Reinicia el consumidor si se cae, hasta que la app lo cancele al apagarse."""
        if not self._config.KAFKA_BOOTSTRAP_SERVERS:
            logger.warning("KAFKA_BOOTSTRAP_SERVERS not set — consumer disabled. "
                           "Set Confluent Cloud credentials in .env to activate.")
            return
        while True:
            try:
                await self.run(group, topics)
                break  # solo termina limpio al propagarse la cancelación
            except asyncio.CancelledError:
                logger.info("Consumer task cancelled — shutting down")
                raise
            except KafkaConnectionError as e:
                logger.error("Kafka connection lost: %s — restarting in %ds", e, self.restart_seconds)
            except Exception as e:
                logger.error("Consumer crashed: %s — restarting in %ds", e, self.restart_seconds)
            await asyncio.sleep(self.restart_seconds)
