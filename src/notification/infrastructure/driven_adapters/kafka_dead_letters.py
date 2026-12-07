"""Adaptador del puerto DeadLetters: guarda el aviso en <tema>.dlq, con el error, para revisarlo y reenviarlo."""
import asyncio
import json
from datetime import UTC, datetime

from aiokafka import AIOKafkaProducer

from notification.domain.model.delivery import Notice
from notification.infrastructure.helpers.kafka import KafkaConfig, connection
from notification.infrastructure.helpers.telemetry import kafka_headers


class KafkaDeadLetters:
    def __init__(self, config: KafkaConfig) -> None:
        self._config = config

    async def set_aside(self, notice: Notice, error: Exception) -> None:
        body = {
            "original_topic": notice.kind,
            "original_payload": notice.payload.decode("utf-8", errors="replace"),
            "error": repr(error),
            "failed_at": datetime.now(UTC).isoformat(),
        }
        async with AIOKafkaProducer(**connection(self._config), acks="all", request_timeout_ms=5000) as producer:
            await asyncio.wait_for(producer.send_and_wait(f"{notice.kind}.dlq", json.dumps(body).encode(),
                                                          headers=kafka_headers()), 10)
