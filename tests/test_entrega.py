"""Un correo por compra aunque Kafka repita el mensaje, y nada se pierde si el correo o Kafka fallan."""
from notification.app_service import container
from notification.domain.model.delivery import MailState
from notification.domain.model.errors import MailRejected as EmailRejected, MailUnavailable as EmailUnavailable
from notification.infrastructure.entry_points.kafka.consumer import RETRY_SECONDS, notice_from
from tests.conftest import COMPRA, Mensaje, correr

consumer = container.consumer


def entregar(msg, con_redis=True):
    return correr(lambda: consumer.deliver(msg), con_redis)


def test_mensaje_repetido_envia_un_solo_correo(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)
    assert entregar(msg) == 0
    assert entregar(msg) == 0
    assert len(buzon.enviados) == 1


def test_compra_y_reembolso_de_la_misma_orden_son_correos_distintos(buzon):
    entregar(Mensaje("purchase.confirmed", COMPRA))
    entregar(Mensaje("order.refunded", {"order_id": 41, "user_id": 3, "user_email": "ana@cinemaplus.co", "movie_id": 12,
                                         "quantity": 2, "total_amount": 45700}))
    assert [t for t, _ in buzon.enviados] == ["purchase.confirmed", "order.refunded"]


def test_cada_pedido_de_contrasena_es_un_correo(buzon):
    for token in ("a", "b"):
        entregar(Mensaje("auth.password_reset_requested", {"user_email": "ana@cinemaplus.co", "customer_name": "Ana", "reset_token": token}))
    assert len(buzon.enviados) == 2


def test_correo_caido_se_reintenta_y_luego_sale(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)
    buzon.fallos.append(EmailUnavailable("Gmail no responde"))
    assert entregar(msg) == RETRY_SECONDS
    assert entregar(msg) == 0
    assert len(buzon.enviados) == 1


def test_direccion_rechazada_va_a_la_cola_de_errores(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)
    buzon.fallos.append(EmailRejected("550 no existe"))
    assert entregar(msg) == 0
    assert [t for t, _ in buzon.apartados] == ["purchase.confirmed"]
    assert entregar(msg) == 0 and buzon.enviados == []  # no se reintenta


def test_si_kafka_tampoco_responde_no_se_pierde(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)
    buzon.fallos.append(EmailRejected("550 no existe"))
    buzon.apartar_falla = True
    assert entregar(msg) == RETRY_SECONDS
    buzon.apartar_falla = False
    assert entregar(msg) == 0
    assert len(buzon.enviados) == 1  # al reintentar, esta vez el correo salió


def test_mensaje_roto_va_a_la_cola_de_errores(buzon):
    assert entregar(Mensaje("purchase.confirmed", b"no es json")) == 0
    assert len(buzon.apartados) == 1


def test_si_otra_copia_lo_esta_enviando_se_espera(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)

    async def otra_copia_y_yo():
        assert await container.sent_mails.claim(notice_from(msg)) is MailState.PENDING
        return await consumer.deliver(msg)
    assert correr(otra_copia_y_yo) == 1
    assert buzon.enviados == []


def test_sin_redis_el_correo_sale_igual(buzon):
    msg = Mensaje("purchase.confirmed", COMPRA)
    assert entregar(msg, con_redis=False) == 0
    assert len(buzon.enviados) == 1


def test_el_lote_vuelve_al_primero_que_fallo_de_cada_particion(buzon):
    class Consumidor:
        vueltas = {}

        def assignment(self):
            return {"p0", "p1"}

        def seek(self, particion, offset):
            self.vueltas[particion] = offset

    p0 = [Mensaje("purchase.confirmed", COMPRA | {"order_id": i}, offset=i) for i in range(3)]
    p1 = [Mensaje("purchase.confirmed", COMPRA | {"order_id": 10}, offset=10)]
    enviar = consumer.handlers["purchase.confirmed"]

    async def falla_la_orden_1(evento):
        if evento["order_id"] == 1:
            raise EmailUnavailable("Gmail no responde")
        await enviar(evento)
    consumer.handlers["purchase.confirmed"] = falla_la_orden_1

    c = Consumidor()
    espera = correr(lambda: consumer.deliver_batch(c, {"p0": p0, "p1": p1}))
    assert espera == RETRY_SECONDS
    assert c.vueltas == {"p0": 1}
    assert sorted(e["order_id"] for _, e in buzon.enviados) == [0, 2, 10]

