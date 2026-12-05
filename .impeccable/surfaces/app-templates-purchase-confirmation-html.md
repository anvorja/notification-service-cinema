---
version: 1
slug: "app-templates-purchase-confirmation-html"
primary_target: "app/templates/purchase_confirmation.html"
related_targets: ["app/templates/refund_confirmation.html","app/templates/password_reset.html"]
---

Scope: los 3 correos transaccionales (compra, reembolso, contraseña). Modo: Read. Se leen en el celular, y el de compra se vuelve a abrir en la puerta del cine para mostrar el QR.

Audiencia y tarea: espectador que necesita encontrar su boleta, su silla y su QR en segundos; quien pidió reembolso necesita monto y referencia; quien olvidó su contraseña necesita el enlace y saber que caduca.

Restricciones: HTML de correo (tablas, estilos en línea, sin JS, sin fuentes web obligatorias); Gmail, Outlook, Apple Mail, modo oscuro. Variables Jinja y cid del QR intactos. Textos conservados; firma CinemaPlus; botón a FRONTEND_URL/profile/purchases.

## Direction contract

THESIS: cada boleta es una ficha catalogada de cinemateca: campos nombrados literalmente, filetes de 1px, el código como signatura y el QR como sello. Rechaza el recibo con degradado, emojis y tarjetas apiladas de colores.
OWN-WORLD: gris archivo #eceef1 como suelo, tarjeta blanca con filete #d6dae0 y radio 6px, tinta #15171a, gris de rótulo #5b6169, un solo acento violeta de sello #4338a8 (filete izquierdo del encabezado de la ficha, rótulo de estado y sello ACTIVA). Rótulos en versalitas espaciadas de 10-11px; datos en 15px con cifras tabulares; códigos en mono. Sin sombras, sin degradados, sin emojis.
STORY: el espectador ve «Compra confirmada», la película y la función en una rejilla de dos columnas, y enseguida su boleta con QR y silla; luego compra y pago, instrucciones y el botón Mis compras.
FIRST VIEWPORT: masthead CINEMAPLUS en versalitas a la izquierda, ORDEN Nº en mono a la derecha; ficha a todo el ancho: rótulo violeta, título 26px, meta; rejilla 2 columnas Teatro/Ubicación/Fecha/Hora/Formato/Total; primera boleta con QR 150px y silla grande.
FORM: Ficha de cinemateca, posición 4 de mi lista ordenada; seed:b2dd2cbaeb31bec5. Raises: un solo campo manda (mapa de jardín), un solo eje vertical (inmersión), nombrar literal (gramática industrial), dos columnas duras (hoja volante).
FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
