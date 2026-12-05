# Probar los correos en un buzón real

Estos scripts disparan cada correo de CinemaPlus de punta a punta en el **entorno local**, para ver cómo se ve en
Gmail, Outlook o el celular. Recorren el mismo camino que una persona: la web, booking, payment, Kafka y notification.

## Antes de empezar

- El entorno local está arriba (`infra-cinema/docker-compose.dev.yml`) y la web responde en `http://lvh.me:8090`.
- La cuenta que va a recibir el correo **ya existe** en el entorno local. Si no, créala en la web con «Registrarse».
- notification tiene configurado un SMTP real (`EMAIL_USER` y `EMAIL_APP_PASSWORD` en su `.env`). Sin él, el correo
  solo se registra en el log como `SIMULATED EMAIL`.
- Los comandos se corren desde la carpeta `notification-service-cinema`.

El correo de destino va siempre en la variable `DESTINO`. No queda escrito en los scripts ni se imprime.

## Correo de compra

```bash
DESTINO=tu@correo.com bash scripts/comprar.sh
```

1. Elige la primera función que empiece en más de una hora y dos sillas libres.
2. Crea la compra y abre el pago en el navegador: es el **sandbox de Wompi**, no se cobra dinero real.
3. Paga con la tarjeta de prueba **4242 4242 4242 4242**, cualquier fecha futura y CVC **123**. El correo que pida
   Wompi puede ser cualquiera.
4. El script espera la confirmación (hasta 10 minutos) y avisa cuando sale el correo con la boleta y el QR.

Opciones:

```bash
# Una función concreta (el id sale en la web o en GET /api/v1/movies/<id>/showtimes)
DESTINO=tu@correo.com FUNCION=23234 bash scripts/comprar.sh

# Sillas concretas
DESTINO=tu@correo.com SILLAS=H7,H8 bash scripts/comprar.sh
```

## Correo de reembolso

```bash
# La compra confirmada más reciente de la cuenta
DESTINO=tu@correo.com bash scripts/reembolso.sh

# Una compra concreta
DESTINO=tu@correo.com ORDEN=72 bash scripts/reembolso.sh
```

**Cancela la compra de verdad:** sus boletas dejan de servir y payment la devuelve en el sandbox de Wompi. Si la
cuenta no tiene compras confirmadas, haz una antes con `comprar.sh`.

## Correo de contraseña

```bash
DESTINO=tu@correo.com bash scripts/contrasena.sh
```

Pide el cambio como «¿Olvidaste tu contraseña?». auth envía uno cada 15 minutos por cuenta; el script borra esa
espera en el Redis local para poder repetir la prueba. Para respetarla:

```bash
DESTINO=tu@correo.com ESPERA=1 bash scripts/contrasena.sh
```

El enlace del correo funciona: si lo usas, cambia la contraseña de esa cuenta en el entorno local.

## Variables

| Variable  | Script          | Para qué                                                               |
| --------- | --------------- | ---------------------------------------------------------------------- |
| `DESTINO` | todos           | Correo de la cuenta local que recibe el correo. Obligatoria.           |
| `FUNCION` | `comprar.sh`    | Id de la función. Por defecto, la primera disponible.                  |
| `SILLAS`  | `comprar.sh`    | Sillas separadas por coma. Por defecto, dos libres de las filas A a J. |
| `ORDEN`   | `reembolso.sh`  | Compra a reembolsar. Por defecto, la confirmada más reciente.          |
| `ESPERA`  | `contrasena.sh` | `1` respeta la espera de 15 minutos entre correos.                     |
| `API`     | todos           | Dirección de la API. Por defecto `http://lvh.me:8090/api/v1`.          |

## Si algo falla

| Mensaje                                  | Qué revisar                                                                   |
| ---------------------------------------- | ----------------------------------------------------------------------------- |
| `booking rechazó la compra`              | Que la cuenta exista y esté activa; el detalle viene en el mensaje.           |
| `No quedaron sillas libres`              | Otra función: `FUNCION=<id>`.                                                 |
| `No apareció el cobro en 2 minutos`      | payment y Kafka: `docker logs cinema-payment`.                                |
| `sigue pendiente`                        | Si ya pagaste, el reconciliador de payment la confirma en menos de un minuto. |
| `El servidor de correo rechazó el envío` | `EMAIL_USER` y `EMAIL_APP_PASSWORD` de notification.                          |
| `No se vio el envío`                     | `docker logs cinema-notification`; en contraseña, que la cuenta exista.       |

Si no llega, revisa también la carpeta de spam.

## Archivos

| Archivo                                       | Qué es                                                          |
| --------------------------------------------- | --------------------------------------------------------------- |
| `comprar.sh`, `reembolso.sh`, `contrasena.sh` | Los tres comandos.                                              |
| `_comun.sh`                                   | Lo que comparten: la sesión de la cuenta y la espera del envío. |
| `_elegir_funcion.py`                          | Elige la función y las sillas para `comprar.sh`.                |

**Solo para el entorno local:** la sesión la emite auth-service dentro de su contenedor, sin la contraseña de la cuenta.
No funcionan contra producción.

## Comandos con mi cuenta

```bash
DESTINO=andres.vorja.vorja@gmail.com bash scripts/comprar.sh
DESTINO=andres.vorja.vorja@gmail.com bash scripts/reembolso.sh
DESTINO=andres.vorja.vorja@gmail.com bash scripts/contrasena.sh
```
