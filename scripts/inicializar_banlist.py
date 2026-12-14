"""Crea las tablas y carga la selección; --actualizar incorpora revisiones verificadas."""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config
from banlist_db import conexion
from herramienta import _normalizar


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--actualizar', action='store_true', help='Actualiza únicamente registros del fichero con fecha igual o posterior')
    actualizar = parser.parse_args().actualizar
    datos = json.loads(config.DATOS_BANLIST.read_text(encoding="utf-8"))
    with conexion() as conn:
        with conn.cursor() as cur:
            cur.execute("""CREATE TABLE IF NOT EXISTS banlist_juegos (
                id text PRIMARY KEY
            )""")
            cur.execute("""CREATE TABLE IF NOT EXISTS banlist_restricciones (
                juego_id text NOT NULL REFERENCES banlist_juegos(id),
                carta_clave text NOT NULL,
                carta_nombre text NOT NULL,
                formato text NOT NULL,
                formato_clave text NOT NULL,
                estado text NOT NULL,
                fuente text NOT NULL,
                consultado date NOT NULL,
                desde date,
                PRIMARY KEY (juego_id, carta_clave, formato_clave)
            )""")
            juegos_nuevos = restricciones_nuevas = 0
            for juego, cartas in datos.items():
                if juego.startswith('_') or not isinstance(cartas, dict):
                    continue
                cur.execute('INSERT INTO banlist_juegos (id) VALUES (%s) ON CONFLICT DO NOTHING', (juego,))
                juegos_nuevos += cur.rowcount
                for clave, ficha in cartas.items():
                    for r in ficha.get('restricciones', []):
                        conflicto = '''ON CONFLICT (juego_id, carta_clave, formato_clave) DO UPDATE SET
                            carta_nombre=EXCLUDED.carta_nombre, formato=EXCLUDED.formato,
                            estado=EXCLUDED.estado, fuente=EXCLUDED.fuente,
                            consultado=EXCLUDED.consultado, desde=EXCLUDED.desde
                            WHERE banlist_restricciones.consultado <= EXCLUDED.consultado''' if actualizar else 'ON CONFLICT DO NOTHING'
                        cur.execute('''INSERT INTO banlist_restricciones
                            (juego_id, carta_clave, carta_nombre, formato, formato_clave, estado, fuente, consultado, desde)
                            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s) ''' + conflicto,
                            (juego, _normalizar(clave), ficha['nombre'], r['formato'], _normalizar(r['formato']),
                             r['estado'], r['fuente'], r['consultado'], r.get('desde')))
                        restricciones_nuevas += cur.rowcount
    print(f'Juegos añadidos: {juegos_nuevos}; restricciones añadidas: {restricciones_nuevas}.')


if __name__ == '__main__':
    main()
