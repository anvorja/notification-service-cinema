# syntax=docker/dockerfile:1
# Dependencias con uv, exactamente las de uv.lock. El entorno queda en /opt/venv y no en /app/.venv: en desarrollo,
# docker-compose.dev.yml monta el repositorio sobre /app y lo taparía.
FROM python:3.12-slim AS build
COPY --from=ghcr.io/astral-sh/uv:0.13.13 /uv /bin/
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PROJECT_ENVIRONMENT=/opt/venv
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH"

WORKDIR /app

# Parches de seguridad de Debian que la imagen base aún no trae. Sin compilador: todas las dependencias traen wheel.
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*

# El servicio va instalado como paquete en /opt/venv: la imagen no necesita el código fuente.
COPY --from=build /opt/venv /opt/venv

RUN adduser --disabled-password --gecos "" appuser
USER appuser

EXPOSE 8001

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')" || exit 1

CMD ["uvicorn", "notification.app_service.main:app", "--host", "0.0.0.0", "--port", "8001"]
