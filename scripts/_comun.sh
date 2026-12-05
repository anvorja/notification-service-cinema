# Lo comparten los scripts de prueba de correos. No se ejecuta solo: lo cargan con `source`.
#
# Solo para el entorno local (infra-cinema/docker-compose.dev.yml): la sesión la emite el propio auth-service dentro de
# su contenedor, así que no hace falta la contraseña de la cuenta. Nunca apuntar esto a producción.
set -euo pipefail

: "${DESTINO:?Falta DESTINO: el correo de la cuenta local que recibe el correo. Ej.: DESTINO=tu@correo bash $0}"
API="${API:-http://lvh.me:8090/api/v1}"

# Sesión de la cuenta DESTINO. El correo viaja por variable de entorno, nunca en la línea de comandos.
sesion() {
  docker exec -e DESTINO="$DESTINO" cinema-auth python -c \
    "import os; from app.core.security import create_access_token; print(create_access_token(os.environ['DESTINO']))"
}

# Lee un campo de un JSON que llega por la entrada estándar. Uso: echo "$json" | campo id
campo() {
  python3 -c "import json, sys; d = json.load(sys.stdin); print(d.get('$1', '') if isinstance(d, dict) else '')"
}

# El correo sale cuando notification lo procesa: se espera a verlo en su registro.
esperar_correo() {
  local clave="$1" hasta=$((SECONDS + ${2:-120}))
  while (( SECONDS < hasta )); do
    if docker logs --since 10m cinema-notification 2>&1 | grep -q "Correo enviado | $clave"; then
      echo "Correo enviado ($clave). Revisa la bandeja de entrada y el spam."
      return 0
    fi
    if docker logs --since 10m cinema-notification 2>&1 | grep -q "Correo apartado en la cola de errores | $clave"; then
      echo "El servidor de correo rechazó el envío ($clave): revisa EMAIL_USER y EMAIL_APP_PASSWORD de notification." >&2
      return 1
    fi
    sleep 3
  done
  echo "No se vio el envío en notification ($clave). Revisa: docker logs cinema-notification" >&2
  return 1
}
