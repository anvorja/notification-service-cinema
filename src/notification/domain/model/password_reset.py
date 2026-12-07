"""Alguien pidió cambiar su contraseña (o auth lo pidió por intentos fallidos): se le manda el enlace para hacerlo."""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PasswordReset:
    """El token es un secreto: abre la cuenta. No se escribe en ningún log (repr=False)."""
    email: str
    customer_name: str
    token: str = field(repr=False)
