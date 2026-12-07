# src/notification/app_service/settings.py — la configuración del servicio, leída del entorno. Solo app_service la
# conoce: a los adaptadores se les entrega al armarlos (container.py).
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    SERVICE_NAME: str = "notification-service"

    # Kafka (Confluent Cloud)
    KAFKA_BOOTSTRAP_SERVERS: str = ""
    # SASL_SSL: Confluent (producción). PLAINTEXT: Kafka en Docker (desarrollo).
    KAFKA_SECURITY_PROTOCOL: str = "SASL_SSL"
    KAFKA_API_KEY: str = ""
    KAFKA_API_SECRET: str = ""
    KAFKA_GROUP_ID: str = "notification-service-group"

    # Recuerda qué correos ya salieron. Vacío: se envían igual, pero podría repetirse alguno.
    REDIS_URL: str = ""

    # Email (Gmail SMTP)
    EMAIL_HOST: str = "smtp.gmail.com"
    EMAIL_PORT: int = 465
    EMAIL_USER: str
    EMAIL_APP_PASSWORD: str
    EMAIL_CONCURRENCY: int = 5  # correos a la vez por copia; Gmail admite unas 15 conexiones en total

    SUPPORT_EMAIL: str = "support@cinema.com"
    FRONTEND_URL: str = "http://localhost:3000"

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",
    }


settings = Settings()
