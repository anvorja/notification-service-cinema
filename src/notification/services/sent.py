# src/notification/services/sent.py
"""Qué correos ya salieron: Kafka puede entregar dos veces el mismo mensaje. Sin Redis se envía igual."""
import logging
from enum import Enum

from redis.asyncio import Redis
from redis.exceptions import RedisError

from notification.core.config import settings

logger = logging.getLogger(__name__)

_SENDING_SECONDS = 60  # si la copia que lo enviaba muere, otra lo toma pasado este tiempo
_REMEMBER_SECONDS = 7 * 24 * 3600  # lo mismo que Kafka guarda los mensajes

_redis = Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_timeout=3, socket_connect_timeout=3) \
    if settings.REDIS_URL else None


class Mail(Enum):
    PENDING = "pendiente"
    SENDING = "enviando"  # lo tiene otra copia
    SENT = "enviado"


async def _run(command: str, *args, **options):
    if _redis is None:
        return None
    try:
        return await getattr(_redis, command)(*args, **options)
    except RedisError as exc:
        logger.warning("Redis no responde, podría repetirse un correo: %r", exc)
        return None


async def claim(key: str) -> Mail:
    """PENDING: le toca a quien pregunta."""
    previous = await _run("set", key, Mail.SENDING.value, nx=True, get=True, ex=_SENDING_SECONDS)
    return Mail(previous) if previous else Mail.PENDING


async def mark_sent(key: str) -> None:
    await _run("set", key, Mail.SENT.value, ex=_REMEMBER_SECONDS)


async def release(key: str) -> None:
    await _run("delete", key)
