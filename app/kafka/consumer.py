# app/kafka/consumer.py
import asyncio
import json
import logging
import ssl

from aiokafka import AIOKafkaConsumer, TopicPartition
from aiokafka.errors import CommitFailedError, KafkaConnectionError

from app.core.config import settings
from app.services.email_service import (
    EmailUnavailable,
    send_purchase_confirmation,
    send_refund_confirmation,
    send_password_reset_email,
)

logger = logging.getLogger(__name__)

TOPICS = ["purchase.confirmed", "order.refunded", "auth.password_reset_requested"]

# How long to wait before restarting the consumer after a failure
_RESTART_DELAY_SECONDS = 10
# Cuánto esperar si el servidor de correo no responde
_RETRY_DELAY_SECONDS = 15


_SENDERS = {
    "purchase.confirmed": send_purchase_confirmation,
    "order.refunded": send_refund_confirmation,
    "auth.password_reset_requested": send_password_reset_email,
}


async def _process(msg) -> None:
    """Lanza EmailUnavailable si el correo se puede reintentar. Lo demás se registra y se sigue."""
    try:
        event = json.loads(msg.value)
        sent = await _SENDERS[msg.topic](event)
        logger.info("%s | topic=%s | order_id=%s", "Correo enviado" if sent else "Correo NO enviado",
                    msg.topic, event.get("order_id"))
    except EmailUnavailable:
        raise
    except Exception as exc:
        logger.error("Mensaje descartado | topic=%s | offset=%s | %r", msg.topic, msg.offset, exc)


async def _commit(consumer: AIOKafkaConsumer) -> None:
    """Si el grupo se reorganizó mientras tanto, otra copia vuelve a leer el mensaje: no hay que reiniciar nada."""
    try:
        await consumer.commit()
    except CommitFailedError:
        logger.warning("El mensaje lo volverá a leer otra copia del servicio")


async def _run_consumer() -> None:
    """Single consumer lifecycle: connect → consume → stop."""
    ssl_context = ssl.create_default_context()
    consumer = AIOKafkaConsumer(
        *TOPICS,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        security_protocol=settings.KAFKA_SECURITY_PROTOCOL,
        sasl_mechanism="PLAIN",
        sasl_plain_username=settings.KAFKA_API_KEY,
        sasl_plain_password=settings.KAFKA_API_SECRET,
        ssl_context=ssl_context,
        group_id=settings.KAFKA_GROUP_ID,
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
        TOPICS,
        settings.KAFKA_GROUP_ID,
    )

    try:
        async for msg in consumer:
            try:
                await _process(msg)
            except EmailUnavailable as exc:
                logger.error("Correo no disponible, se reintenta en %ds: %s", _RETRY_DELAY_SECONDS, exc)
                await asyncio.sleep(_RETRY_DELAY_SECONDS)
                consumer.seek(TopicPartition(msg.topic, msg.partition), msg.offset)
                continue
            await _commit(consumer)
    finally:
        await consumer.stop()
        logger.info("Notification consumer stopped")


async def start_consumer() -> None:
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
            await _run_consumer()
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
