"""Una compra ya pagada y confirmada por booking: lo que la persona necesita para entrar a la sala."""
from dataclasses import dataclass
from datetime import date, datetime


@dataclass(frozen=True)
class Ticket:
    """Una boleta. Su código es el que va en el QR y se valida en la puerta."""
    code: str
    seat: str
    status: str


@dataclass(frozen=True)
class Show:
    """La función. Puede faltar algún dato: una compra sin función elegida se confirma igual."""
    theater_name: str | None = None
    theater_location: str | None = None
    day: date | None = None
    time: str | None = None
    format: str | None = None


@dataclass(frozen=True)
class Movie:
    title: str
    genre: str | None = None
    duration_minutes: int | None = None
    rating: str | None = None


@dataclass(frozen=True)
class PurchaseConfirmation:
    """El aviso de una compra confirmada: a quién va, qué compró y sus boletas."""
    order_id: int
    email: str
    customer_name: str
    movie: Movie
    show: Show
    quantity: int
    total_amount: float
    purchased_at: datetime | None
    payment_last_four: str
    tickets: tuple[Ticket, ...]
    transaction_id: str | None = None
