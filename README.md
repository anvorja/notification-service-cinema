# notification-service-cinema

Envía los emails transaccionales del sistema (confirmación de compra,
reembolso, reseteo de contraseña) reaccionando a eventos de Kafka — no
expone lógica de negocio propia ni tiene base de datos.

## Responsabilidad

Puramente reactivo: consume eventos, renderiza una plantilla HTML y envía un
correo. No valida reglas de negocio; si algo falla, ver "Envío masivo y fallos".

## Stack

- FastAPI + Uvicorn, puerto **8001** (sin ruta pública vía Traefik — servicio interno)
- `aiokafka` para el consumer
- `aiosmtplib` + `jinja2` para el envío (plantillas HTML en `src/notification/templates/`)
- `segno` para el QR de cada boleta: se genera aquí y va adjunto al correo (`cid:`). El código con el que se entra a
  la sala no sale a ningún servicio externo, y Gmail y Outlook sí muestran la imagen.
- Redis para no repetir correos; sin base de datos propia

## Eventos Kafka

Consume:

| Topic | Envía |
|---|---|
| `purchase.confirmed` | Email de confirmación de compra |
| `order.refunded` | Email de confirmación de reembolso |
| `auth.password_reset_requested` | Email de reseteo de contraseña |

**Por qué `purchase.confirmed` y no `payment.success`:** `booking-service`
publica `purchase.confirmed` solo *después* de confirmar la compra sin
conflictos (tickets ya materializados en BD). Escuchar `payment.success`
directamente mandaría el correo antes de saber si la compra sobrevive a un
posible conflicto de doble venta.

Contrato completo de cada evento (payload, productor, semántica): ver
`../kafka-schemas-cinema/event_contracts_operativos.md`.

`auto_offset_reset="latest"` — al arrancar sin offsets previos no reenvía eventos históricos.

**Cada evento se valida antes de procesarlo** contra el schema de su topic (`src/notification/infrastructure/entry_points/kafka/contracts.py`). Si no lo
cumple, va a `<topic>.dlq` con el campo que falló, sin el valor recibido. Se ignoran los campos que el schema no
conoce, para que un productor pueda agregar uno opcional sin romper este servicio. Las copias de
`src/notification/infrastructure/entry_points/kafka/schemas/` vienen de `kafka-schemas-cinema`: se actualizan allá con `python copias.py`, no a mano aquí.

## Envío masivo y fallos

- **Varios a la vez:** cada copia envía `EMAIL_CONCURRENCY` correos en paralelo.
- **Las contraseñas no hacen fila:** `auth.password_reset_requested` se lee aparte (grupo `<KAFKA_GROUP_ID>-password`).
- **Proveedor caído o cupo agotado:** se reintenta cada 15 s; los correos esperan en Kafka.
- **Dirección rechazada o mensaje roto:** se guarda en `<tema>.dlq`, sin detener a los demás.
- **Sin repetidos:** Redis recuerda 7 días qué correos salieron. Si Redis no responde, se envía igual. Si una copia muere
  justo entre enviar y anotarlo, el correo puede salir dos veces, con el mismo `Message-ID`.

Si `EMAIL_USER` o `EMAIL_APP_PASSWORD` están vacíos, no se intenta conectar
a SMTP: se loguea `SIMULATED EMAIL → To: ... | Subject: ...` y se considera
enviado. Útil para desarrollo local sin credenciales de Gmail reales.

## Variables de entorno

| Variable | Para qué |
|---|---|
| `KAFKA_BOOTSTRAP_SERVERS` / `KAFKA_API_KEY` / `KAFKA_API_SECRET` | Credenciales de Confluent Cloud |
| `KAFKA_GROUP_ID` | Grupo de consumidor (default `notification-service-group`) |
| `EMAIL_HOST` / `EMAIL_PORT` | Servidor SMTP (default Gmail, 465 SSL o 587 STARTTLS) |
| `EMAIL_USER` / `EMAIL_APP_PASSWORD` | Credenciales SMTP — vacías = modo simulado |
| `EMAIL_CONCURRENCY` | Correos a la vez por copia (default 5; Gmail admite unas 15 conexiones en total) |
| `REDIS_URL` | Recuerda qué correos salieron; vacía, podría repetirse alguno |
| `SUPPORT_EMAIL` | Email de soporte inyectado en las plantillas |
| `FRONTEND_URL` | Base para el link de reseteo de contraseña |

Ver `.env.example` para la plantilla completa. `Settings.model_config` tiene
`extra: "ignore"` — no falla si Render inyecta variables no declaradas
(ver `../IMPLEMENTATION-GUIDE.md` Fase 0 para el porqué de esto).

## Dependencias de red

Kafka, Redis y el servidor SMTP. No llama por HTTP a otro microservicio ni a servicios externos.

## Correr en local

Las dependencias se manejan con [uv](https://docs.astral.sh/uv/): `pyproject.toml` las declara y `uv.lock` fija
todas, también las indirectas. Para añadir una: `uv add <paquete>==<versión>` (o `uv add --dev …`), nunca con pip.

```bash
# Standalone (requiere Kafka accesible y las credenciales en .env)
uv sync                     # crea .venv con exactamente lo de uv.lock (Python según .python-version)
uv run uvicorn notification.main:app --reload --port 8001

# Como parte del stack completo
cd ../infra-cinema
docker compose -f docker-compose.yml -f docker-compose.dev.yml up --build notification-service
```

`GET /health` reporta `degraded` si la tarea del consumer no está corriendo.

## Arquitectura

El servicio va pasando a la plantilla limpia (hexagonal) de la guía de Python, por pasos (`MIGRACION-PYTHON.md` en la
documentación de conjunto). `src/notification/` tiene ya los paquetes de la plantilla —`domain/model`,
`domain/usecase`, `infrastructure/` y `app_service/`—. Del código de antes solo queda `main.py`, que pasa a
`app_service/` en su propio PR.

Las reglas se comprueban en el CI:

```bash
uv run lint-imports                     # capas, dominio sin frameworks, y lo nuevo sin apoyarse en el código de antes
uv run pytest -m architecture           # nombres del dominio y paquetes permitidos
```

Cuando un módulo de antes migra, se quita de las dos listas de legado (el contrato `LEGADO` en `pyproject.toml` y
`LEGADO` en `tests/architecture/test_arquitectura.py`). Las listas solo se acortan.

## Pruebas

`tests/` prueba lo que dice cada correo (compra, reembolso, contraseña), que los datos del cliente no inyecten HTML, cómo se clasifica cada error del servidor de correo, y la entrega: un correo por compra aunque Kafka repita el mensaje, reintentos con el correo caído, cola de errores, otra copia enviándolo y Redis caído. El servidor de correo y Kafka se simulan: nunca sale un correo de verdad.

Corren contra un Redis desechable, que se vacía en cada prueba:

```bash
docker run -d --rm --name pruebas-redis -p 127.0.0.1:56379:6379 redis:7-alpine
uv sync
TEST_REDIS_URL=redis://localhost:56379/15 uv run pytest -q
```

Con `--cov` al final se mide la cobertura, ramas incluidas (`[tool.coverage]` en `pyproject.toml`). El CI la exige: mínimo 80 %, y publica
`coverage.xml` como artefacto «cobertura».

Ignoran `REDIS_URL`, las credenciales de correo y el `.env`, y usan `TEST_REDIS_URL`: nunca tocan el Redis de
desarrollo. En CI corren en el job «Calidad y build», con Redis como contenedor del job.

## Ver los correos en un buzón real

`scripts/` dispara cada correo de punta a punta en el entorno local (`infra-cinema/docker-compose.dev.yml`), para ver
cómo se ve en Gmail, Outlook o el celular. `DESTINO` es el correo de una cuenta que ya existe en el entorno local; el
correo sale por el SMTP que tenga configurado notification.

| Script | Qué hace | Correo |
|---|---|---|
| `comprar.sh` | Compra 2 boletas de la primera función disponible y abre el pago en el sandbox de Wompi (tarjeta 4242 4242 4242 4242, fecha futura, CVC 123). Espera la confirmación. | Compra, con el QR de cada boleta |
| `reembolso.sh` | Cancela la compra confirmada más reciente de la cuenta (o `ORDEN=<id>`) y payment la devuelve en el sandbox. **Cancela la compra de verdad.** | Reembolso |
| `contrasena.sh` | Pide el cambio como «¿Olvidaste tu contraseña?». Borra la espera de 15 minutos en el Redis local para poder repetirlo (`ESPERA=1` la respeta). | Enlace para restablecer la contraseña |

```bash
DESTINO=<correo de la cuenta> bash scripts/comprar.sh
DESTINO=<correo de la cuenta> bash scripts/reembolso.sh
DESTINO=<correo de la cuenta> bash scripts/contrasena.sh
```

Opcionales de `comprar.sh`: `FUNCION=<id>` y `SILLAS=H7,H8`. Solo sirven en local: la sesión la emite auth-service
dentro de su contenedor, sin la contraseña de la cuenta. El correo de destino va en la variable, nunca en el script, y
la URL de Wompi que se muestra no lo lleva.

Guía completa, con opciones y qué revisar si algo falla: [scripts/README.md](scripts/README.md).

## Trazas

Cada petición recibe un `trace_id` (OpenTelemetry) que sigue por HTTP y por Kafka en el encabezado W3C `traceparent`.
Sale en cada línea de log (`trace_id=…`) y vuelve al cliente en `X-Request-Id`: con él se encuentra la misma compra en
los logs de todos los servicios. Cada correo se envía dentro de la traza de la compra que lo pidió. Con
`OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` (lo pone `infra-cinema/docker-compose.monitoring.yml`) las trazas se envían a
Jaeger; sin ella, el id igual viaja. Código en `src/notification/infrastructure/helpers/telemetry.py`.

## Flujo de trabajo: Gitflow

| Rama        | Sale de   | Entra a (vía PR)         | Método en GitHub | Para |
| ----------- | --------- | ------------------------ | ---------------- | ---- |
| `main`      | —         | —                        | —                | Lo que está en producción. Cada merge es una versión. |
| `develop`   | `main`    | —                        | —                | Integración de lo próximo a publicar. Rama por defecto. |
| `feature/*` | `develop` | `develop`                | **Squash**       | Una funcionalidad o cambio: `feature/mi-cambio`. |
| `release/*` | `develop` | `main` y luego `develop` | **Merge** a `main`; **Squash** a `develop` | Preparar una versión: `release/1.0.0`. Solo ajustes finales. |
| `hotfix/*`  | `main`    | `main` y luego `develop` | **Merge** a `main`; **Squash** a `develop` | Corrección urgente en producción. |

- **Nadie hace push directo** a `main` ni a `develop`: todo entra por pull request, con los checks de CI en verde.
- **En `develop` se usa squash:** cada feature queda como un solo commit con el título del PR.
- **En `main` se usa merge commit:** cada release o hotfix queda visible como una unidad.
- **Todavía no hay releases:** la app no está completa, así que `main` se queda como está hasta el
  primer `release/*`. Desde entonces, cada versión se etiqueta en `main` (`git tag -a v1.0.0`) con
  [versionado semántico](https://semver.org/lang/es/).

```bash
git switch develop && git pull
git switch -c feature/mi-cambio
# ...commits...
git push -u origin feature/mi-cambio   # abrir PR hacia develop → Squash and merge
```

## CI/CD

GitHub Actions (`.github/workflows/`) corre en cada PR hacia `main` o `develop`. Los rulesets exigen
estos checks; si se renombra un job, hay que actualizar `.github/rulesets/*.json`.

| Check | Qué revisa |
| ----- | ---------- |
| `Lint` | Ruff con las reglas de `ruff.toml`. |
| `Calidad y build` | Instala las dependencias, compila todo el código y carga la app con configuración falsa (sin base de datos ni Kafka). |
| `Imagen Docker` | Construye la imagen y comprueba que la app carga dentro de ella, sin red. |

Con cada push a `develop` o `main` (es decir, al fusionar un PR), y solo si pasaron los checks, se
publica en Docker Hub **la misma imagen que se probó** (no se reconstruye):

- `develop` → `<usuario>/notification-service-cinema:develop` y `:<sha>`
- `main` → `<usuario>/notification-service-cinema:latest` y `:<sha>`

El flujo no despliega en ningún servicio (tampoco en Render): solo publica la imagen.

### Configuración en GitHub (una vez)

- **Rulesets:** `main` y `develop` se protegen importando `.github/rulesets/main.json` y
  `.github/rulesets/develop.json` en *Settings → Rules → Rulesets → Import a ruleset*. Exigen PR, los
  checks de la tabla de arriba, y no permiten borrar la rama ni forzar pushes. `main` solo acepta
  merge commit y `develop` solo squash.
- **Settings → General:** rama por defecto `develop`; permitir merge commits y squash (no rebase);
  activar *Automatically delete head branches*.
- **Secrets** (*Settings → Secrets and variables → Actions*): `DOCKER_USERNAME` y `DOCKER_TOKEN`
  (token de acceso de Docker Hub con permiso de escritura).
