#!/usr/bin/env bash
# Prueba el correo de CONTRASEÑA en el entorno local: pide el cambio como lo hace «¿Olvidaste tu contraseña?» y espera
# el correo con el enlace. El enlace funciona de verdad: si lo usas, la contraseña de la cuenta local cambia.
#
#   DESTINO=<correo de la cuenta> bash scripts/contrasena.sh
#
# auth envía uno cada 15 minutos por cuenta. Este script borra esa espera en el Redis local para poder repetir la
# prueba; con ESPERA=1 la respeta.
source "$(dirname "$0")/_comun.sh"

if [ "${ESPERA:-0}" != "1" ]; then
  CLAVE=$(DESTINO="$DESTINO" python3 -c "import hashlib, os; print('password_reset_sent:' + hashlib.sha256(os.environ['DESTINO'].lower().encode()).hexdigest())")
  docker exec cinema-redis redis-cli DEL "$CLAVE" >/dev/null
fi

ANTES=$(docker logs --since 10m cinema-notification 2>&1 | grep -c "Correo enviado | mail:auth.password_reset_requested:" || true)
CODIGO=$(DESTINO="$DESTINO" API="$API" python3 -c "
import json, os, urllib.request
req = urllib.request.Request(os.environ['API'] + '/auth/password-reset/request', method='POST',
                             data=json.dumps({'email': os.environ['DESTINO']}).encode(), headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(req, timeout=15) as r:
    print(r.status)")
[ "$CODIGO" = "202" ] || { echo "auth respondió $CODIGO" >&2; exit 1; }
echo "Cambio de contraseña pedido. Esperando el correo..."

# El correo de contraseña no tiene número de orden: se espera a que aparezca un envío nuevo de ese tipo.
for _ in $(seq 1 40); do
  AHORA=$(docker logs --since 10m cinema-notification 2>&1 | grep -c "Correo enviado | mail:auth.password_reset_requested:" || true)
  if [ "$AHORA" -gt "$ANTES" ]; then echo "Correo enviado. Revisa la bandeja de entrada y el spam."; exit 0; fi
  sleep 3
done
echo "No se vio el envío: la cuenta debe existir y estar activa, y con ESPERA=1 solo sale uno cada 15 minutos." >&2
exit 1
