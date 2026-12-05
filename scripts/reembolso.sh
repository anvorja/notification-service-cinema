#!/usr/bin/env bash
# Prueba el correo de REEMBOLSO en el entorno local: cancela una compra confirmada de la cuenta, payment la devuelve en
# el sandbox de Wompi y llega el correo de reembolso.
#
#   DESTINO=<correo de la cuenta> bash scripts/reembolso.sh            la compra confirmada más reciente
#   DESTINO=<correo de la cuenta> ORDEN=72 bash scripts/reembolso.sh   una compra concreta
#
# Ojo: cancela la compra de verdad (sus boletas dejan de servir). Para tener una que cancelar: scripts/comprar.sh.
source "$(dirname "$0")/_comun.sh"

TOKEN=$(sesion)

if [ -z "${ORDEN:-}" ]; then
  ORDEN=$(curl -s "$API/purchases?limit=50" -H "Authorization: Bearer $TOKEN" | python3 -c "
import json, sys
confirmadas = [p['id'] for p in json.load(sys.stdin) if p.get('status') == 'confirmed']
print(max(confirmadas) if confirmadas else '')")
  [ -n "$ORDEN" ] || { echo "La cuenta no tiene compras confirmadas. Haz una con scripts/comprar.sh" >&2; exit 1; }
fi
echo "Cancelando y reembolsando la compra $ORDEN..."

RESP=$(curl -s -X POST "$API/purchases/$ORDEN/cancel" -H "Authorization: Bearer $TOKEN")
ESTADO=$(echo "$RESP" | campo status)
case "$ESTADO" in
  refunded) echo "Compra $ORDEN reembolsada."; esperar_correo "mail:order.refunded:$ORDEN" ;;
  *) echo "booking no la reembolsó: $RESP" >&2; exit 1 ;;
esac
