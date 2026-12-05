"""
Elige una función de la cartelera local y prepara compras con pares de sillas libres. Lo usa scripts/comprar.sh.

Variables: API, FUNCION (opcional, id de la función) y SILLAS (opcional, ej. H7,H8). Imprime un JSON con el título de
la función y los intentos de compra, en orden: si una silla está retenida por otra compra en curso (eso no sale en la
lista de ocupadas), comprar.sh prueba con el siguiente par.
"""
import json
import os
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

API = os.environ["API"]
FUNCION = os.environ.get("FUNCION", "")
SILLAS = os.environ.get("SILLAS", "")


def get(path):
    with urllib.request.urlopen(API + path, timeout=15) as r:
        return json.load(r)


def elegir():
    limite = (datetime.now(ZoneInfo("America/Bogota")) + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M")
    for movie in get("/movies?limit=20"):
        for s in get(f"/movies/{movie['id']}/showtimes"):
            if FUNCION:
                if str(s["id"]) == FUNCION:
                    return movie, s
            elif f"{s['show_date']} {s['show_time']}" >= limite and s["available_tickets"] >= 2:
                return movie, s
    raise SystemExit("No hay funciones disponibles en la cartelera local")


def pares(movie, s):
    if SILLAS:
        return [SILLAS.split(",")]
    ocupadas = set(get(f"/purchases/showtimes/{s['id']}/occupied-seats?movie_id={movie['id']}"
                       f"&show_date={s['show_date']}&show_time={s['show_time']}").get("seats", []))
    # Filas generales (las K a P cuestan más). Primero el centro de la sala.
    orden = [f"{f}{n}" for f in "HGFEDCBAIJ" for n in range(5, 11)] + [f"{f}{n}" for f in "ABCDEFGHIJ" for n in range(1, 5)]
    libres = [x for x in orden if x not in ocupadas]
    return [libres[i:i + 2] for i in range(0, min(len(libres), 20), 2)]


movie, s = elegir()
print(json.dumps({
    "titulo": f"{movie['title']} · {s['theater_name']} · {s['show_date']} {s['show_time']}",
    "intentos": [{"movie_id": movie["id"], "quantity": len(par), "show_date": s["show_date"], "show_time": s["show_time"],
                  "showtime_id": s["id"], "selected_seats": par, "concessions": []} for par in pares(movie, s)],
}))
