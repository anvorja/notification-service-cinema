---
name: CinemaPlus · Correos transaccionales
description: Ficha de cinemateca para la boleta, el reembolso y la contraseña, en HTML de correo.
colors:
  seal-violet: "#4338a8"
  archive-ground: "#eceef1"
  card-white: "#ffffff"
  ink: "#15171a"
  body-graphite: "#3c4148"
  label-gray: "#5b6169"
  card-rule: "#d6dae0"
  hairline: "#eef0f3"
  note-paper: "#f6f7f9"
  seal-tint: "#f4f3fb"
  dark-ground: "#111316"
  dark-card: "#1a1d21"
  dark-rule: "#2c3036"
  dark-note: "#22252a"
  dark-tint: "#22213a"
  dark-ink: "#eef0f3"
  dark-label: "#a1a7b0"
  dark-seal: "#b4adff"
  dark-seal-rule: "#8a80ff"
typography:
  display:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "28px"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.015em"
  amount:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "38px"
    fontWeight: 700
    lineHeight: 1.05
    letterSpacing: "-0.02em"
    fontFeature: "tnum"
  seat:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "30px"
    fontWeight: 700
    lineHeight: 1
    fontFeature: "tnum"
  headline:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "26px"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.01em"
  title:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "12px"
    fontWeight: 700
    letterSpacing: "0.14em"
  value:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 600
    lineHeight: 1.35
    fontFeature: "tnum"
  body:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.6
  label:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "11px"
    fontWeight: 400
    letterSpacing: "0.1em"
  wordmark:
    fontFamily: "Archivo, 'Helvetica Neue', Helvetica, Arial, sans-serif"
    fontSize: "13px"
    fontWeight: 700
    letterSpacing: "0.24em"
  mono:
    fontFamily: "'SFMono-Regular', Menlo, Consolas, monospace"
    fontSize: "14px"
    fontWeight: 600
    letterSpacing: "0.02em"
rounded:
  seal: "4px"
  card: "6px"
spacing:
  gutter: "6px"
  pad-mobile: "18px"
  pad: "24px"
  stack: "16px"
  ground: "28px"
components:
  button-primary:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.card-white}"
    typography: "{typography.value}"
    rounded: "{rounded.card}"
    padding: "15px 20px"
    width: "100%"
  button-primary-dark:
    backgroundColor: "{colors.dark-ink}"
    textColor: "{colors.ink}"
  seal:
    textColor: "{colors.seal-violet}"
    rounded: "{rounded.seal}"
    padding: "4px 8px"
  card-ficha:
    backgroundColor: "{colors.card-white}"
    rounded: "{rounded.card}"
    padding: "24px"
  card-note:
    backgroundColor: "{colors.note-paper}"
    rounded: "{rounded.card}"
    padding: "20px 24px"
  qr-cell:
    backgroundColor: "{colors.card-white}"
    rounded: "{rounded.seal}"
    padding: "5px"
    size: "140px"
---

# Design System: CinemaPlus · Correos transaccionales

## Overview

**Creative North Star: "Ficha de cinemateca"**

Cada correo es una ficha catalogada de archivo fílmico: una tarjeta blanca sobre un suelo gris de archivo, campos nombrados literalmente con su rótulo encima del dato, filetes de 1px que separan celdas como en un fichero, el código de la boleta como signatura en monoespaciada y el estado como un sello violeta estampado. Nada decora: la estructura es la identidad. La boleta de compra, el reembolso y el cambio de contraseña comparten el mismo marco (masthead, ficha, nota, cierre, pie) y solo cambia qué dato manda: la película y el QR, el monto devuelto o el botón.

El medio es HTML de correo: tablas `role="presentation"`, estilos en línea, sin JavaScript, ancho máximo de 600px. Archivo se carga como fuente web solo donde el cliente lo admite (Apple Mail, iOS); Gmail y Outlook caen a Helvetica/Arial, y el sistema tiene que verse correcto con ese respaldo, porque es lo que ve la mayoría. El modo oscuro se resuelve con clases bajo `prefers-color-scheme: dark` (`ink`, `mute`, `card`, `rule`, `seal`, `sealrule`, `btn`, `note`, `tint`) que sobrescriben los valores en línea con `!important`.

La identidad de los correos es propia y deliberadamente independiente de los diseños de temporada de cinema_ui (Tablero y Glass): convive con ambos sin tomar nada de ninguno. Se rechaza el recibo con degradado, los emojis y las tarjetas apiladas de colores.

**Key Characteristics:**
- Un solo acento, el violeta de sello, usado como tinta de estado y como filete bajo el encabezado de la ficha.
- Rótulo encima del dato: versalitas espaciadas de 11px sobre valores de 15px con cifras tabulares.
- Rejilla de dos o tres columnas que se mantiene también en el celular, porque los datos son cortos.
- Plano: sin sombras ni degradados; la profundidad es suelo gris, tarjeta blanca y filete.
- El QR vive siempre en una celda blanca, también en modo oscuro.

## Colors

Grises fríos de archivo con un único violeta de sello; el color nunca adorna, solo marca estado.

### Primary
- **Violeta de sello** (seal-violet): el sello de estado (CONFIRMADO, ACTIVO, REEMBOLSADO), la palabra de estado dentro del saludo, el filete inferior de 2px del encabezado de la ficha y los enlaces. En modo oscuro pasa a violeta claro (dark-seal) para texto y borde del sello, y a dark-seal-rule para el filete.

### Neutral
- **Suelo de archivo** (archive-ground): fondo del cuerpo y del contenedor exterior; también color del preheader oculto.
- **Blanco de ficha** (card-white): fondo de la tarjeta principal y, siempre, de la celda del QR.
- **Tinta** (ink): títulos, valores de campo, el wordmark y el fondo del botón.
- **Grafito de cuerpo** (body-graphite): párrafos de cuerpo, listas e instrucciones.
- **Gris de rótulo** (label-gray): rótulos de campo, subtítulos, número de orden del masthead, «Boleta n de N» y el pie.
- **Filete de tarjeta** (card-rule): borde de la tarjeta, de la nota y de la celda del QR, y filete entre secciones.
- **Filete fino** (hairline): divisiones internas de la rejilla (arriba de cada fila y entre columnas) y entre boletas.
- **Papel de nota** (note-paper): fondo de la tarjeta secundaria de instrucciones o avisos.
- **Tinte de sello** (seal-tint): banda de aviso de seguridad dentro de la ficha de contraseña.
- **Familia oscura** (dark-ground, dark-card, dark-rule, dark-note, dark-tint, dark-ink, dark-label): los mismos papeles en modo oscuro; el botón se invierte a fondo dark-ink con texto ink.

### Named Rules
**The One Seal Rule.** El violeta es la única tinta de color y significa estado o vínculo. Nunca rellena fondos grandes, nunca va en titulares, nunca aparece un segundo acento.

**The White QR Rule.** La celda del QR lleva `bgcolor` y fondo blanco en línea y no tiene clase de modo oscuro: el escáner de la puerta necesita módulos negros sobre blanco aunque el resto del correo esté en oscuro.

## Typography

**Display Font:** Archivo (con 'Helvetica Neue', Helvetica, Arial)
**Body Font:** Archivo (con el mismo respaldo)
**Label/Mono Font:** 'SFMono-Regular', Menlo, Consolas, monospace para códigos, transacciones, número de orden y enlace de respaldo

**Character:** una grotesca de oficina técnica que se lee como formulario impreso; en Gmail se convierte en Helvetica/Arial sin perder la jerarquía, porque esta descansa en peso, tamaño y espaciado, no en el dibujo de la letra.

### Hierarchy
- **Display** (700, 28px, 1.12; 24px en móvil): el título de la película en la cabecera de la ficha.
- **Amount** (700, 38px, 1.05; 32px en móvil): el monto reembolsado, el dato que manda en ese correo.
- **Seat** (700, 30px, 1): la silla junto a cada QR.
- **Headline** (700, 26px, 1.15; 22px en móvil): el titular del correo, fuera de la tarjeta.
- **Title** (700, 12px, 0.14em, mayúsculas): título de cada sección de la ficha y de la nota.
- **Value** (600, 15px, 1.35, cifras tabulares; 17px/700 para el dato fuerte como fecha, horario y total): el valor de cada campo.
- **Body** (400, 15px, 1.6; 14px/1.7 en listas y cierres): saludo y explicaciones.
- **Label** (400, 11px, 0.1em, mayúsculas): el rótulo encima de cada valor.
- **Wordmark** (700, 13px, 0.24em): CINEMAPLUS en el masthead.
- **Mono** (600, 14px, 0.02em, corte en cualquier carácter): códigos de boleta e IDs; 12px para el número de orden del masthead y el enlace de respaldo.

### Named Rules
**The Literal Label Rule.** Cada dato lleva encima su nombre literal (Teatro, Horario, Código, Monto reembolsado). Un rótulo nombra el campo que tiene debajo; nunca es una frase decorativa suelta sobre un titular.

**The Tabular Rule.** Toda cifra (montos, horas, fechas, sillas, órdenes) usa cifras tabulares; todo identificador copiable va en mono y puede partirse en cualquier carácter.

## Layout

Una columna de 600px máximo centrada sobre el suelo, con 28px de suelo arriba y abajo (16px y 10px de lado en móvil). El orden vertical es fijo: masthead (wordmark a la izquierda, ORDEN Nº en mono a la derecha), titular y saludo fuera de la tarjeta con 6px de margen, la ficha, 16px de separación, la nota, el cierre y el pie. Dentro de la ficha el relleno lateral es 24px (18px bajo 620px).

La ficha se organiza en secciones con título; cada sección es una rejilla de filas de dos o tres celdas de ancho igual, separadas por filetes finos. La rejilla no colapsa en el celular: los datos son cortos y ganan al leerse lado a lado. Cada boleta es una fila con la celda del QR (140px más 5px de marco) a la izquierda y silla, código, sello y «Boleta n de N» a la derecha. Un único punto de quiebre, 620px, solo reduce rellenos y los tres tamaños grandes.

## Elevation & Depth

Plano por completo. No hay sombras ni degradados: la profundidad se lee por capas tonales (suelo de archivo, tarjeta blanca, nota en papel más gris) y por filetes de 1px. El único trazo más grueso es el filete violeta de 2px bajo el encabezado de la ficha.

### Named Rules
**The Paper Stack Rule.** La jerarquía de superficies es suelo, ficha, nota; nada flota sobre la ficha. Si algo necesita destacarse se resuelve con tamaño o con el sello, nunca con sombra.

## Shapes

Esquinas apenas suavizadas: 6px para la tarjeta, la nota y el botón; 4px para el sello y el marco del QR. Bordes de 1px en todas las superficies, 1.5px en el sello. Los filetes internos son rectos y de punta a punta de la celda, como las líneas de una ficha impresa.

## Components

### Buttons
Un solo botón por correo, sólido y a todo el ancho, como una orden firme.
- **Shape:** esquinas suaves (6px).
- **Primary:** fondo tinta, texto blanco, Archivo 600 de 15px, relleno 15px 20px (con `mso-padding-alt` para Outlook); el enlace es `display:block`, así toda la celda es tocable y supera los 44px.
- **Modo oscuro:** se invierte a fondo claro con texto tinta.
- **Respaldo:** en el correo de contraseña, debajo va el enlace completo en mono de 12px.

### Cards / Containers
- **Ficha:** fondo blanco, borde 1px filete de tarjeta, 6px de radio, relleno 24px. Cabecera con el dato que manda (película o monto) y el sello alineado arriba a la derecha, cerrada por el filete violeta de 2px.
- **Nota:** papel de nota, mismo borde y radio, relleno 20px 24px; lleva instrucciones o plazos.
- **Banda de aviso:** dentro de la ficha, fondo tinte de sello entre filetes, texto tinta de 14px.

### Ficha Field (signature)
El componente que define el sistema: rótulo en versalitas de 11px gris y debajo el valor de 15px en tinta con cifras tabulares, a 3px. Variantes: fuerte (17px, 700) para fecha, horario y total; mono (14px, corte en cualquier carácter) para códigos e IDs. Los campos se agrupan en filas de dos o tres celdas con filete fino arriba y entre columnas.

### Seal (signature)
Rótulo de estado: borde violeta de 1.5px, radio 4px, relleno 4px 8px, 11px 700 en mayúsculas con 0.14em, sin salto de línea. Va en la cabecera de la ficha y bajo cada código de boleta.

### Ticket Row (signature)
QR de 140px generado con segno (escala 8, margen 2) y adjunto como imagen `cid:`, sobre celda blanca con borde y 5px de marco; a la derecha la silla en 30px, el código en mono, el sello del estado y «Boleta n de N». El `alt` lleva el código.

### Navigation
Masthead de texto: CINEMAPLUS en versalitas espaciadas a la izquierda, número de orden en mono gris a la derecha. No hay logotipo en imagen.

## Do's and Don'ts

### Do:
- **Do** escribir todo en tablas `role="presentation"` con estilos en línea, y dar a cada color en línea su clase de modo oscuro (`ink`, `mute`, `card`, `rule`, `seal`, `sealrule`, `btn`, `note`, `tint`).
- **Do** mantener la celda del QR en blanco (`bgcolor` y `background` #ffffff) sin clase de modo oscuro, y el QR como adjunto `cid:` generado por segno.
- **Do** conservar intactos los nombres de las variables Jinja y los `cid` (`qr{i}@cinemaplus`); las pruebas y el envío dependen de ellos.
- **Do** poner el rótulo literal encima de cada dato y usar cifras tabulares en toda cifra.
- **Do** comprobar cada correo con el respaldo Helvetica/Arial, que es lo que muestra Gmail.
- **Do** limitar el violeta al sello, al filete de la cabecera y a los enlaces.

### Don't:
- **Don't** usar sombras, degradados ni emojis; tampoco tarjetas apiladas de colores.
- **Don't** introducir un segundo color de acento ni pintar fondos grandes de violeta.
- **Don't** tomar colores, fuentes ni piezas de Tablero o Glass de cinema_ui; la identidad del correo es propia.
- **Don't** usar imágenes `data:` (Gmail no las muestra), JavaScript ni texto dentro de imágenes.
- **Don't** colapsar la rejilla de campos a una columna en el celular.
- **Don't** poner frases decorativas en versalitas sobre los titulares; las versalitas solo rotulan campos y secciones.
