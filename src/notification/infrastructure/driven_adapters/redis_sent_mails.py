"""
Adaptador del puerto SentMails con Redis: qué correos ya salieron. La clave es Notice.key (mail:<tipo>:<referencia>),
compartida con quien relea el servicio. Sin Redis el correo sale igual: puede repetirse alguno, pero ninguno se pierde.
"""
import logging

from redis.asyncio import Redis
from redis.exceptions import RedisError

from notification.domain.model.delivery import MailState, Notice

logger = logging.getLogger(__name__)

SENDING_SECONDS = 60  # si la copia que lo enviaba muere, otra lo toma pasado este tiempo
REMEMBER_SECONDS = 7 * 24 * 3600  # lo mismo que Kafka guarda los mensajes


class RedisSentMails:
    def __init__(self, redis_url: str) -> None:
        self.redis: Redis | None = Redis.from_url(redis_url, decode_responses=True, socket_timeout=3,
                                                  socket_connect_timeout=3) if redis_url else None

    async def _run(self, command: str, *args, **options):
        if self.redis is None:
            return None
        try:
            return await getattr(self.redis, command)(*args, **options)
        except RedisError as exc:
            logger.warning("Redis no responde, podría repetirse un correo: %r", exc)
            return None

    async def claim(self, notice: Notice) -> MailState:
        previous = await self._run("set", notice.key, MailState.SENDING.value, nx=True, get=True, ex=SENDING_SECONDS)
        return MailState(previous) if previous else MailState.PENDING

    async def mark_sent(self, notice: Notice) -> None:
        await self._run("set", notice.key, MailState.SENT.value, ex=REMEMBER_SECONDS)

    async def release(self, notice: Notice) -> None:
        await self._run("delete", notice.key)
