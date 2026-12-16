#!/usr/bin/env python3
"""Genera ekiwi.json (coches y motos de Ekiwi con posición, batería y si están libres).

Fuentes:
  - TMF (réplica de lectura): vehículos, su telemetría (posición y batería) y las
    reservas en curso para saber si están en uso. Solo vehículos y matrículas,
    nunca datos de personas.
  - INVERS (API OneAPI, solo lectura), opcional: si hay EKIWI_INVERS_ID y
    EKIWI_INVERS_SECRET, la posición y la batería salen de ahí.

Variables de entorno (secretos de GitHub):
  EKIWI_INVERS_ID, EKIWI_INVERS_SECRET   client id y client secret de la API de INVERS
  EKIWI_DB_URL                            (opcional) postgresql://usuario:clave@host:5432/base
  EKIWI_SQL_OCUPADOS                      (opcional) consulta que devuelve una columna con
                                          las matrículas ocupadas ahora; por defecto, ver abajo

Uso:
  python3 scripts/ekiwi.py salida/ekiwi.json
  python3 scripts/ekiwi.py --diagnostico      # enseña la estructura de un vehículo (sin valores)
"""
import base64
import datetime
import json
import os
import pathlib
import re
import sys
import urllib.parse
import urllib.request
import zoneinfo

BASE = "https://api.invers.com"

SQL_OCUPADOS = """
select c.licenseplate from reservations r
join cars c on c.id = r.currentcar
where r.starttime <= now() and coalesce(r.effectiveendtime, r.endtime) > now()
"""


def pide(metodo, ruta, cab):
    url = ruta if ruta.startswith("http") else BASE + ruta
    if urllib.parse.urlparse(url).netloc != urllib.parse.urlparse(BASE).netloc:
        raise RuntimeError("Dirección inesperada")  # las credenciales solo viajan a INVERS
    rq = urllib.request.Request(url, method=metodo, headers={"accept": "application/json", **cab})
    with urllib.request.urlopen(rq, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def token():
    cred = base64.b64encode(
        f"{os.environ['EKIWI_INVERS_ID']}:{os.environ['EKIWI_INVERS_SECRET']}".encode()).decode()
    j = pide("POST", "/auth/oauth/token?grant_type=client_credentials", {"authorization": "Basic " + cred})
    return j["access_token"]


def busca(o, rx, prof=0):
    """Primer valor cuyo nombre case con rx, en cualquier nivel."""
    if not isinstance(o, (dict, list)) or prof > 6:
        return None
    items = list(o.items()) if isinstance(o, dict) else list(enumerate(o))
    for k, v in items:
        if isinstance(k, str) and re.search(rx, k, re.I) and v not in (None, "", {}, []):
            return v
    for _, v in items:
        r = busca(v, rx, prof + 1)
        if r is not None:
            return r
    return None


def num(v):
    if isinstance(v, dict):
        v = v.get("value")
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def posicion(e):
    p = busca(e, r"^(geo_?)?position$|^location$|^coordinates$|^geo")
    if isinstance(p, dict):
        lat = num(busca(p, r"^lat(itude)?$"))
        lon = num(busca(p, r"^(lon|lng|long(itude)?)$"))
        if lat is not None and lon is not None:
            return lat, lon
        p = busca(p, r"^coordinates$")
    if isinstance(p, list) and len(p) >= 2:  # GeoJSON: [lon, lat]
        return num(p[1]), num(p[0])
    return num(busca(e, r"^lat(itude)?$")), num(busca(e, r"^(lon|lng|long(itude)?)$"))


def vehiculos_invers():
    cab = {"authorization": "Bearer " + token()}
    vehs, sig, n = [], "/vehicles?limit=100", 0
    while sig and n < 20:
        n += 1
        j = pide("GET", sig, cab)
        lista = j if isinstance(j, list) else (j.get("data") or j.get("vehicles") or j.get("items") or [])
        vehs += lista
        c = ((j.get("cursors") or {}).get("next") or j.get("next")) if isinstance(j, dict) else None
        sig = None if not c or not lista else (c if c.startswith(("http", "/")) else "/vehicles?limit=100&cursor=" + urllib.parse.quote(c))
    for v in vehs:
        e = v.get("latest_vehicle_state")
        if not e and v.get("id"):
            try:
                e = pide("GET", f"/vehicles/{urllib.parse.quote(str(v['id']))}/latest-vehicle-state", cab)
            except Exception:
                e = {}
        v["_estado"] = e or {}
    return vehs


SQL_VEHICULOS = """
select c.id::text as id, c.licenseplate as matricula, coalesce(cc.name, c.model) as nombre,
       c.model as modelo, c.fuel_level as bateria, c.status::text as estado
from cars c
left join lateral (select x.name from carconfigs x where x.car = c.id
                   order by x.ispublished desc nulls last, x.isdefault desc nulls last limit 1) cc on true
"""


def conecta():
    import psycopg  # pip install "psycopg[binary]"
    return psycopg.connect(os.environ["EKIWI_DB_URL"], sslmode="require", connect_timeout=20,
                           options="-c default_transaction_read_only=on -c statement_timeout=20000")


def vehiculos_db():
    """Vehículos desde la réplica de TMF: posición y batería salen de la telemetría del propio coche."""
    out = []
    with conecta() as con, con.cursor() as cur:
        cur.execute(SQL_VEHICULOS)
        for id_, mat, nombre, modelo, bat, estado in cur.fetchall():
            try:
                e = json.loads(estado) if estado else {}
            except ValueError:
                e = {}
            if not isinstance(e, (dict, list)):
                e = {}
            if bat is not None and busca(e, r"^(state_of_charge|soc|battery_?level|fuel_?level)$") is None:
                e = {**e, "battery_level": float(bat)} if isinstance(e, dict) else {"battery_level": float(bat)}
            out.append({"id": id_, "license_plate": mat, "custom_name": nombre, "model": modelo, "_estado": e})
    return out


def diagnostico_db():
    """Columnas de las tablas de vehículos y estructura (sin valores) de la telemetría de un coche."""
    with conecta() as con, con.cursor() as cur:
        cur.execute("""select table_name, string_agg(column_name || ' (' || data_type || ')', ', ' order by ordinal_position)
                       from information_schema.columns where table_schema = 'public'
                       and table_name in ('cars', 'carconfigs') group by table_name""")
        for t, cols in cur.fetchall():
            print(t, "→", cols)
    vs = vehiculos_db()
    print(len(vs), "vehículos")
    if vs:
        print(json.dumps(esquema(vs[0]["_estado"]), indent=1, ensure_ascii=False))


def ocupadas():
    """Matrículas con reserva en curso, o None si no hay base de datos configurada o falla."""
    url = os.environ.get("EKIWI_DB_URL")
    if not url:
        return None
    try:
        import psycopg  # pip install "psycopg[binary]"
        with psycopg.connect(url, sslmode="require", connect_timeout=20,
                             options="-c default_transaction_read_only=on -c statement_timeout=20000") as con:
            with con.cursor() as cur:
                cur.execute(os.environ.get("EKIWI_SQL_OCUPADOS") or SQL_OCUPADOS)
                return {re.sub(r"[\s-]", "", str(f[0])).upper() for f in cur.fetchall()}
    except Exception as e:  # el mapa sigue funcionando, pero sin saber si están libres
        print("AVISO: no se pudo saber qué vehículos están en uso:", type(e).__name__, str(e)[:200])
        return None


def esquema(o):
    """Estructura sin valores (para ajustar la lectura sin enseñar datos)."""
    if isinstance(o, dict):
        return {k: esquema(v) for k, v in list(o.items())[:60]}
    if isinstance(o, list):
        return [esquema(o[0])] if o else []
    return type(o).__name__


def main():
    usa_invers = bool(os.environ.get("EKIWI_INVERS_ID"))
    if "--diagnostico" in sys.argv and not usa_invers:
        return diagnostico_db()
    if "--diagnostico" in sys.argv:
        vs = vehiculos_invers()
        print(len(vs), "vehículos")
        if vs:
            print(json.dumps(esquema(vs[0]), indent=1, ensure_ascii=False))
        return
    salida = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "ekiwi.json")
    vs = vehiculos_invers() if usa_invers else vehiculos_db()
    oc = ocupadas()
    out, sin_pos = [], 0
    for v in vs:
        e = v["_estado"]
        lat, lon = posicion(e)
        if lat is None or lon is None:
            sin_pos += 1
            continue
        mat = re.sub(r"[\s-]", "", str(busca(v, r"^license_?plate$") or "")).upper()
        nombre = busca(v, r"^custom_name$") or " ".join(
            str(x) for x in (busca(v, r"^brand$"), busca(v, r"^model$")) if x)
        bat = num(busca(e, r"^(state_of_charge|soc|battery_?level|fuel_?level)$"))
        if bat is not None and bat <= 1:
            bat *= 100
        tipo = str(busca(v, r"^(vehicle_)?type$") or nombre or "")
        out.append({
            "id": str(v.get("id") or mat),
            "tipo": "moto" if re.search(r"moto|scooter|bike|silence|niu", tipo, re.I) else "coche",
            "nombre": nombre,
            "lat": round(lat, 6), "lon": round(lon, 6),
            "bateria": None if bat is None else round(bat),
            "enUso": None if oc is None else mat in oc,
        })
    ahora = datetime.datetime.now(zoneinfo.ZoneInfo("Europe/Madrid")).replace(microsecond=0)
    salida.parent.mkdir(parents=True, exist_ok=True)
    salida.write_text(json.dumps({"fecha": ahora.isoformat(), "vehiculos": out},
                                 ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(out)} vehículos → {salida} ({sin_pos} sin posición)")
    if not out:
        sys.exit("Ningún vehículo con posición: ejecuta con --diagnostico y ajusta la lectura")


if __name__ == "__main__":
    main()
