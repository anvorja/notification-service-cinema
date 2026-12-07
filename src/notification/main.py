# src/notification/main.py — LEGADO: la app (lifespan y /health). Pasa a app_service/main.py en su propio PR, junto con
# el comando de arranque en el Dockerfile y en los compose de desarrollo de infra.
import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from prometheus_fastapi_instrumentator import Instrumentator

from notification.app_service.container import consumer
from notification.infrastructure.helpers import telemetry

telemetry.setup_logging()
logger = logging.getLogger(__name__)

_consumer_task: asyncio.Task | None = None


@asynccontextmanager
async def lifespan(_app: FastAPI):
    global _consumer_task
    logger.info("Starting Notification Service...")
    _consumer_task = asyncio.create_task(consumer.start())
    logger.info("Notification Service ready — consuming Kafka events")
    yield
    logger.info("Shutting down Notification Service...")
    if _consumer_task:
        _consumer_task.cancel()
        try:
            await _consumer_task
        except asyncio.CancelledError:
            pass


app = FastAPI(title="Notification Service", lifespan=lifespan)

# Métricas de Prometheus (latencia/conteo por endpoint) en /metrics
telemetry.setup(app, "notification-service")

Instrumentator().instrument(app).expose(app)


@app.get("/health")
async def health():
    consumer_running = _consumer_task is not None and not _consumer_task.done()
    return {
        "status": "healthy" if consumer_running else "degraded",
        "consumer": "running" if consumer_running else "stopped",
    }
