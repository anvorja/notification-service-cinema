# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Espectador:** recibe el correo justo después de pagar y lo vuelve a abrir en la puerta del cine para presentar el QR de cada boleta. Lo lee sobre todo en el celular (app de Gmail u Outlook, a veces en modo oscuro), de pie y con poca luz en la entrada; también en computador.
- **Cliente que pidió un reembolso:** necesita saber que el dinero vuelve, cuánto y con qué referencia.
- **Persona que olvidó su contraseña:** necesita un enlace claro y saber que caduca.
- **Staff de entrada:** escanea el QR desde la pantalla del celular del espectador con `cinema-scanner-ui`.

## Product Purpose

notification-service envía los correos transaccionales de CinemaPlus, la plataforma de una cadena de cine en Colombia: confirmación de compra con una boleta y su QR por silla, confirmación de reembolso y enlace para cambiar la contraseña. Éxito: el espectador encuentra su boleta en segundos y el QR se lee a la primera en la puerta.

## Positioning

El correo de compra es la boleta: no hay boleta impresa. Cada silla lleva su propio código y QR, generado dentro del servicio y adjunto al correo; ningún servicio externo recibe el código.

## Operating Context

- Plantillas Jinja2 en `src/notification/templates/` (`purchase_confirmation.html`, `refund_confirmation.html`, `password_reset.html`), enviadas por SMTP con aiosmtplib. El QR va como imagen adjunta referenciada con `cid:`.
- Clientes de correo reales: Gmail (web y app), Outlook, Apple Mail. HTML de correo: tablas, estilos en línea, sin JavaScript; Gmail no muestra imágenes `data:`.
- Idioma español (Colombia); montos en COP.
- La web (`cinema_ui`) alterna dos diseños por temporada (Tablero y Glass). Decisión del usuario (2026-12-05): los correos tienen **identidad propia**, sobria y atemporal, que convive con ambas temporadas sin depender de ninguna.

## Capabilities and Constraints

- Datos de la compra: película, género, duración, clasificación, teatro, ubicación, fecha y hora de la función, formato, número de orden, fecha y hora de compra, cantidad, total, estado, boletas (código, silla, estado, QR), últimos cuatro dígitos y transacción. Cualquier dato de la función puede faltar y se muestra como «Por confirmar».
- Reembolso: orden, película, cantidad, monto, transacción, id de reembolso, fecha.
- Contraseña: enlace con token a `FRONTEND_URL/reset-password`.
- El botón de la compra lleva a `FRONTEND_URL/profile/purchases` (Mis compras).
- Las variables Jinja y el `cid` del QR no cambian de nombre: las pruebas (`tests/test_correos.py`) y el envío dependen de ellos.
- Los textos de los correos se conservan; solo se cambia la firma a CinemaPlus (decisión del usuario, 2026-12-05).

## Brand Commitments

Nombre: **CinemaPlus** (antes los correos firmaban «Cinema Tickets»; se reemplaza). Interfaz en español. No hay logotipo en imagen registrado.

## Evidence on Hand

Solo los datos reales de cada evento. No hay pósters en el evento de compra, ni testimonios ni promociones: no inventarlos.

## Product Principles

1. La boleta primero: el QR y la silla se encuentran sin desplazarse por instrucciones.
2. Montos, horas y códigos sin ambigüedad: COP explícito, cifras legibles, código copiable.
3. Funciona en cualquier cliente de correo, también en modo oscuro y sin imágenes cargadas.
4. Sobriedad: el correo es un comprobante y una boleta, no una pieza publicitaria.

## Accessibility & Inclusion

Contraste suficiente en claro y en modo oscuro forzado por el cliente; texto real (no imágenes de texto); `alt` en cada QR con el código; objetivos táctiles de 44px en botones y enlaces.
