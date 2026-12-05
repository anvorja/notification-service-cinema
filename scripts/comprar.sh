#!/usr/bin/env bash
# Prueba el correo de COMPRA de punta a punta en el entorno local: compra 2 boletas, abre el pago en el sandbox de
# Wompi (sin dinero real) y espera a que llegue el correo con la boleta y el QR.
#
#   DESTINO=<correo de la cuenta> bash scripts/comprar.sh
#
# Opcionales: FUNCION=<id de la función> y SILLAS=H7,H8. Sin ellas elige la primera función de la cartelera que
# empiece en más de una hora y dos sillas libres de las filas generales (A a J).
#
# En Wompi paga con la tarjeta de prueba 4242 4242 4242 4242, cualquier fecha futura y CVC 123. El correo que pida
# Wompi puede ser cualquiera: el de CinemaPlus va a la cuenta DESTINO.
source "$(dirname "$0")/_comun.sh"

TOKEN=$(sesion)

ELEGIDA=$(FUNCION="${FUNCION:-}" SILLAS="${SILLAS:-}" API="$API" python3 "$(dirname "$0")/_elegir_funcion.py")
echo "Función: $(echo "$ELEGIDA" | campo titulo)"

ID=""
while read -r BODY; do
  RESP=$(curl -s -X POST "$API/purchases" -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
    -H "Idempotency-Key: prueba-correo-$(date +%s%N)" -d "$BODY")
  ID=$(echo "$RESP" | campo id)
  [ -n "$ID" ] && break
  echo "$RESP" | grep -q '"CONFLICT"' || { echo "booking rechazó la compra: $RESP" >&2; exit 1; }
done < <(echo "$ELEGIDA" | python3 -c "import json, sys; [print(json.dumps(b)) for b in json.load(sys.stdin)['intentos']]")
[ -n "$ID" ] || { echo "No quedaron sillas libres en esa función: prueba con FUNCION=<otra>" >&2; exit 1; }
echo "Compra creada: $ID · sillas $(echo "$BODY" | python3 -c "import json, sys; print(', '.join(json.load(sys.stdin)['selected_seats']))")"

URL=""
for _ in $(seq 1 60); do
  sleep 2
  URL=$(curl -s "$API/payments/orders/$ID" -H "Authorization: Bearer $TOKEN" | python3 -c "
import json, sys
from urllib.parse import urlsplit, parse_qsl, urlencode, urlunsplit
try:
    u = json.load(sys.stdin).get('checkout_url') or ''
except ValueError:
    u = ''
if u:  # sin el correo del comprador: no hace falta para pagar y así no queda en la pantalla
    p = urlsplit(u)
    u = urlunsplit(p._replace(query=urlencode([(k, v) for k, v in parse_qsl(p.query) if k != 'customer-data:email'])))
print(u)")
  [ -n "$URL" ] && break
done
[ -n "$URL" ] || { echo "No apareció el cobro en 2 minutos: revisa payment y Kafka" >&2; exit 1; }

echo
echo "Paga en Wompi (sandbox): $URL"
echo "Tarjeta de prueba: 4242 4242 4242 4242 · fecha futura · CVC 123"
command -v xdg-open >/dev/null && xdg-open "$URL" >/dev/null 2>&1 || true
echo
echo "Esperando el pago (hasta 10 minutos)..."
for _ in $(seq 1 200); do
  ESTADO=$(curl -s "$API/purchases/$ID" -H "Authorization: Bearer $TOKEN" | campo status)
  case "$ESTADO" in
    confirmed) echo "Compra $ID confirmada."; esperar_correo "mail:purchase.confirmed:$ID"; exit $? ;;
    cancelled) echo "La compra $ID se canceló (pago rechazado o vencido)." >&2; exit 1 ;;
  esac
  sleep 3
done
echo "La compra $ID sigue pendiente: si ya pagaste, el reconciliador de payment la confirma en menos de un minuto." >&2
exit 1
