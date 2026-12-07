"""
Un aviso por enviar y en qué va su entrega. Kafka puede entregar dos veces el mismo mensaje y varias copias del
servicio leen a la vez: cada aviso sale una sola vez.
"""
from dataclasses import dataclass
from enum import Enum


class MailState(Enum):
    PENDING = "pendiente"  # nadie lo ha enviado: le toca a quien pregunta
    SENDING = "enviando"   # lo tiene otra copia en este momento
    SENT = "enviado"


class Delivery(Enum):
    DONE = "listo"              # salió, ya había salido, o se apartó para revisarlo a mano
    BUSY = "ocupado"            # otra copia lo está enviando: volver a mirar en un momento
    RETRY_LATER = "reintentar"  # el correo o la cola de errores no respondieron: nada se perdió


@dataclass(frozen=True)
class Notice:
    """
    kind: qué aviso es (el nombre del evento que lo pidió). reference: a qué se refiere (la compra, o la huella del
    mensaje si no trae una). payload: lo que llegó, tal cual, para apartarlo si no se puede enviar.
    """
    kind: str
    reference: str
    payload: bytes

    @property
    def key(self) -> str:
        """Su identidad: la usan el registro de enviados (Redis) y el log que leen los scripts de prueba."""
        return f"mail:{self.kind}:{self.reference}"
