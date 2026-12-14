"""Consulta de las restricciones de cartas en PostgreSQL."""

import psycopg2
import re

import config
from herramienta import _normalizar


def conexion():
    if not config.DATABASE_URL:
        raise RuntimeError("No está configurada la base de datos de la banlist.")
    return psycopg2.connect(config.DATABASE_URL, connect_timeout=10)


def juegos():
    with conexion() as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM banlist_juegos ORDER BY id")
            return [row[0] for row in cur.fetchall()]


def consultar(juego, carta=None, formato=None):
    """Devuelve datos parciales; no presupone legalidad para lo no registrado."""
    if not isinstance(juego, str) or not juego.strip() or len(juego) > 80:
        raise ValueError("El juego es obligatorio y debe tener hasta 80 caracteres.")
    for valor in (carta, formato):
        if valor is not None and (not isinstance(valor, str) or not 2 <= len(valor.strip()) <= 80):
            raise ValueError("La carta y el formato deben tener entre 2 y 80 caracteres.")
    juego = juego.strip()
    carta = carta.strip() if carta else None
    formato = formato.strip() if formato else None
    with conexion() as conn:
        conn.set_session(readonly=True)
        with conn.cursor() as cur:
            cur.execute("SELECT 1 FROM banlist_juegos WHERE id = %s", (juego,))
            if not cur.fetchone():
                raise ValueError("Juego no disponible en la banlist.")
            cur.execute("""
                SELECT carta_clave, carta_nombre, formato, estado, fuente,
                       consultado::text, desde::text
                FROM banlist_restricciones
                WHERE juego_id = %s
                ORDER BY carta_nombre, formato
            """, (juego,))
            rows = cur.fetchall()
    cartas = {}
    for clave, nombre, fmt, estado, fuente, consultado, desde in rows:
        item = cartas.setdefault(clave, {"carta": nombre, "restricciones": []})
        restriccion = {"formato": fmt, "estado": estado, "fuente": fuente, "consultado": consultado}
        if desde:
            restriccion["desde"] = desde
        item["restricciones"].append(restriccion)
    if carta is None:
        if formato:
            cartas = {k: v for k, v in cartas.items() if any(
                _normalizar(r['formato']) == _normalizar(formato) for r in v['restricciones'])}
        return {"juego": juego, "lista": list(cartas.values()), "formato_solicitado": formato}
    clave_buscada = _normalizar(carta)
    exacta = cartas.get(clave_buscada)
    if exacta:
        cartas = {clave_buscada: exacta}
    else:
        # Los nombres pueden corresponder a otras ediciones no registradas.
        # El código identifica la impresión; el nombre solo pide aclaración.
        candidatas = {}
        nombres = {}
        for clave, ficha in cartas.items():
            match = re.match(r'^([A-Za-z]{1,4}\d{1,2}-\d{3})\s+(.+)$', ficha['carta'])
            if match:
                if clave_buscada == _normalizar(match.group(1)):
                    candidatas[clave] = ficha
                if clave_buscada == _normalizar(match.group(2)):
                    nombres[clave] = ficha
        if not candidatas and nombres:
            return {"juego": juego, "carta": carta, "encontrada": False,
                    "ambigua": True, "candidatas": sorted(c['carta'] for c in nombres.values())}
        cartas = candidatas
    if len(cartas) > 1:
        return {"juego": juego, "carta": carta, "encontrada": False,
                "ambigua": True, "candidatas": sorted(c['carta'] for c in cartas.values())}
    if not cartas:
        return {"juego": juego, "carta": carta, "encontrada": False, "estado": "desconocida"}
    return {"juego": juego, "encontrada": True, "formato_solicitado": formato, **next(iter(cartas.values()))}
