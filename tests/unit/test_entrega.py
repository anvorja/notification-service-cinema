"""La regla de entrega en el dominio, con dobles de los puertos: sin Redis, Kafka ni servidor de correo."""
import asyncio

import pytest

from notification.domain.model.delivery import Delivery, MailState, Notice
from notification.domain.model.errors import MailRejected, MailUnavailable
from notification.domain.usecase.deliver_notice import DeliverNoticeUseCase

AVISO = Notice(kind="purchase.confirmed", reference="41", payload=b"{}")


class Registro:
    """Doble de SentMails: guarda el estado de cada aviso en memoria."""
    def __init__(self, inicial=None):
        self.estado = dict(inicial or {})

    async def claim(self, notice):
        previo = self.estado.get(notice.key)
        if previo is None:
            self.estado[notice.key] = MailState.SENDING
            return MailState.PENDING
        return previo

    async def mark_sent(self, notice):
        self.estado[notice.key] = MailState.SENT

    async def release(self, notice):
        self.estado.pop(notice.key, None)


class Cola:
    """Doble de DeadLetters."""
    def __init__(self, falla=False):
        self.apartados, self.falla = [], falla

    async def set_aside(self, notice, error):
        if self.falla:
            raise ConnectionError("Kafka caído")
        self.apartados.append((notice.key, error))


def entregar(registro, cola, envio):
    return asyncio.run(DeliverNoticeUseCase(registro, cola).deliver(AVISO, envio))


async def sale():
    pass


def falla(error):
    async def envio():
        raise error
    return envio


def test_la_clave_es_la_de_siempre():
    assert AVISO.key == "mail:purchase.confirmed:41"


def test_sale_y_queda_como_enviado():
    registro = Registro()
    assert entregar(registro, Cola(), sale) is Delivery.DONE
    assert registro.estado[AVISO.key] is MailState.SENT


@pytest.mark.parametrize(("estado", "resultado"), [(MailState.SENT, Delivery.DONE), (MailState.SENDING, Delivery.BUSY)])
def test_ya_enviado_u_ocupado_no_se_vuelve_a_enviar(estado, resultado):
    enviados = []

    async def envio():
        enviados.append(1)
    assert entregar(Registro({AVISO.key: estado}), Cola(), envio) is resultado
    assert enviados == []


def test_correo_caido_lo_suelta_para_reintentar():
    registro = Registro()
    assert entregar(registro, Cola(), falla(MailUnavailable("Gmail no responde"))) is Delivery.RETRY_LATER
    assert AVISO.key not in registro.estado


def test_lo_que_nunca_va_a_salir_se_aparta_y_no_se_repite():
    registro, cola = Registro(), Cola()
    assert entregar(registro, cola, falla(MailRejected("550 no existe"))) is Delivery.DONE
    assert [clave for clave, _ in cola.apartados] == [AVISO.key]
    assert registro.estado[AVISO.key] is MailState.SENT


def test_si_no_se_puede_apartar_se_reintenta_y_nada_se_pierde():
    registro = Registro()
    assert entregar(registro, Cola(falla=True), falla(ValueError("mensaje roto"))) is Delivery.RETRY_LATER
    assert AVISO.key not in registro.estado
