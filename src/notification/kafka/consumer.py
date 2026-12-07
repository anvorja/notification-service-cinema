# src/notification/kafka/consumer.py
import asyncio
import hashlib
import json
import logging
import ssl
from datetime import datetime, timezone

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from aiokafka.errors import CommitFailedError, KafkaConnectionError

from notification.core.config import settings
from notification.core.telemetry import consuming, kafka_headers
from notification.kafka.contracts import checked
from notification.app_service.container import order_refunded, purchase_confirmed
from notification.domain.model.errors import MailUnavailable
from notification.services.email_service import send_password_reset_email
from notification.services.sent import Mail, claim, mark_sent, release

logger = logging.getLogger(__name__)

# Las contraseñas van aparte: en un estreno no esperan detrás de miles de confirmaciones.
GROUPS = {
    settings.KAFKA_GROUP_ID: ["purchase.confirmed", "order.refunded"],
    f"{settings.KAFKA_GROUP_ID}-password": ["auth.password_reset_requested"],
}

# How long to wait before restarting the consumer after a failure
_RESTART_DELAY_SECONDS = 10
# Cuánto esperar si el servidor de correo no responde
_RETRY_DELAY_SECONDS = 15

_SENDERS = {
    "purchase.confirmed": purchase_confirmed,  # ya en el dominio: domain/usecase/notify_purchase.py
    "order.refunded": order_refunded,  # ya en el dominio: domain/usecase/notify_refund.py
    "auth.password_reset_requested": send_password_reset_email,
}


def _connection() -> dict:
    return {
        "bootstrap_servers": settings.KAFKA_BOOTSTRAP_SERVERS,
        "security_protocol": settings.KAFKA_SECURITY_PROTOCOL,
        "sasl_mechanism": "PLAIN",
        "sasl_plain_username": settings.KAFKA_API_KEY,
        "sasl_plain_password": settings.KAFKA_API_SECRET,
        "ssl_context": ssl.create_default_context(),
    }


async def _set_aside(msg, error: Exception) -> None:
    """Lo guarda en <tema>.dlq para revisarlo y reenviarlo."""
    body = {
        "original_topic": msg.topic,
        "original_payload": (msg.value or b"").decode("utf-8", errors="replace"),
        "error": repr(error),
        "failed_at": datetime.now(timezone.utc).isoformat(),
    }
    async with AIOKafkaProducer(**_connection(), acks="all", request_timeout_ms=5000) as producer:
        await asyncio.wait_for(producer.send_and_wait(f"{msg.topic}.dlq", json.dumps(body).encode(),
                                                                 headers=kafka_headers()), 10)


def _key(msg) -> str:
    """Un solo correo de cada tipo por compra, aunque el mensaje se publique dos veces."""
    try:
        order = json.loads(msg.value).get("order_id")
    except (ValueError, AttributeError):
        order = None
    return f"mail:{msg.topic}:{order or hashlib.sha256(msg.value or b'').hexdigest()}"


async def _deliver(msg) -> int:
    """Segundos que hay que esperar para reintentarlo. 0: no hay nada más que hacer."""
    with consuming(msg.topic, msg.headers):
        return await _deliver_traced(msg)


async def _deliver_traced(msg) -> int:
    key = _key(msg)
    state = await claim(key)
    if state is not Mail.PENDING:
        return 0 if state is Mail.SENT else 1
    try:
        await _SENDERS[msg.topic](checked(msg.topic, msg.value))
        logger.info("Correo enviado | %s", key)
    except MailUnavailable as exc:
        logger.error("Correo no disponible, se reintenta en %ds: %s", _RETRY_DELAY_SECONDS, exc)
        await release(key)
        return _RETRY_DELAY_SECONDS
    except Exception as exc:  # dirección rechazada o mensaje roto: reintentar no sirve, pero no se pierde
        logger.error("Correo apartado en la cola de errores | %s | %r", key, exc)
        try:
            await _set_aside(msg, exc)
        except Exception as kafka_error:
            logger.error("No se pudo apartar, se reintenta: %r", kafka_error)
            await release(key)
            return _RETRY_DELAY_SECONDS
    await mark_sent(key)
    return 0


async def _deliver_batch(consumer: AIOKafkaConsumer, batch: dict) -> int:
    """Envía varios a la vez y deja cada partición en el primero que falló."""
    results = await asyncio.gather(*(asyncio.gather(*map(_deliver, messages)) for messages in batch.values()))
    for (partition, messages), waits in zip(batch.items(), results, strict=True):
        failed = next((msg for msg, wait in zip(messages, waits, strict=True) if wait), None)
        if failed and partition in consumer.assignment():
            consumer.seek(partition, failed.offset)
    return max(map(max, results))


async def _commit(consumer: AIOKafkaConsumer) -> None:
    """Si el grupo se reorganizó mientras tanto, otra copia vuelve a leer el mensaje: no hay que reiniciar nada."""
    try:
        await consumer.commit()
    except CommitFailedError:
        logger.warning("El mensaje lo volverá a leer otra copia del servicio")


async def _run_consumer(group: str, topics: list[str]) -> None:
    """Single consumer lifecycle: connect → consume → stop."""
    consumer = AIOKafkaConsumer(
        *topics,
        **_connection(),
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
    await _commit(consumer)
    logger.info(
        "Notification consumer started | topics=%s | group=%s",
        topics,
        group,
    )

    try:
        while True:
            batch = await consumer.getmany(timeout_ms=1000, max_records=settings.EMAIL_CONCURRENCY)
            if batch:
                wait = await _deliver_batch(consumer, batch)
                await _commit(consumer)
                await asyncio.sleep(wait)
    finally:
        await consumer.stop()
        logger.info("Notification consumer stopped")


async def start_consumers() -> None:
    await asyncio.gather(*(_supervise(group, topics) for group, topics in GROUPS.items()))


async def _supervise(group: str, topics: list[str]) -> None:
    """
    Consumer supervisor loop. Restarts the consumer if it crashes.
    Runs indefinitely until the task is cancelled by the app lifespan.
    """
    if not settings.KAFKA_BOOTSTRAP_SERVERS:
        logger.warning(
            "KAFKA_BOOTSTRAP_SERVERS not set — consumer disabled. "
            "Set Confluent Cloud credentials in .env to activate."
        )
        return

    while True:
        try:
            await _run_consumer(group, topics)
            # _run_consumer exited cleanly (only happens on CancelledError propagation)
            break
        except asyncio.CancelledError:
            logger.info("Consumer task cancelled — shutting down")
            raise
        except KafkaConnectionError as e:
            logger.error("Kafka connection lost: %s — restarting in %ds", e, _RESTART_DELAY_SECONDS)
        except Exception as e:
            logger.error("Consumer crashed: %s — restarting in %ds", e, _RESTART_DELAY_SECONDS)

        await asyncio.sleep(_RESTART_DELAY_SECONDS)
