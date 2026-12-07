"""La conexión a Kafka, la misma para leer los avisos y para apartar los que fallan."""
import ssl
from typing import Protocol


class KafkaConfig(Protocol):
    KAFKA_BOOTSTRAP_SERVERS: str
    KAFKA_SECURITY_PROTOCOL: str
    KAFKA_API_KEY: str
    KAFKA_API_SECRET: str


def connection(config: KafkaConfig) -> dict:
    return {
        "bootstrap_servers": config.KAFKA_BOOTSTRAP_SERVERS,
        "security_protocol": config.KAFKA_SECURITY_PROTOCOL,
        "sasl_mechanism": "PLAIN",
        "sasl_plain_username": config.KAFKA_API_KEY,
        "sasl_plain_password": config.KAFKA_API_SECRET,
        "ssl_context": ssl.create_default_context(),
    }
