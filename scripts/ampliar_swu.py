"""Ampliación aditiva del piloto SWU a partir de capturas locales. Simula por defecto."""
import argparse
from collections import Counter, defaultdict
import json
import os
from pathlib import Path
import sys
import uuid

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codigos_swu import COLECCIONES, REIMPRESIONES
from scripts.importar_swu import (PILOTO, TABLAS, agregar_grupo, contrastar,
                                  contrastar_db, exigir, identidad)

ESTANDAR = {**PILOTO, 'TWI':259, 'LOF':267, 'IBH':104, 'SEC':266, 'G25':2, 'P25':10,
            'LAW':267, 'TS26':88, 'ASH':267, 'HMW':277, 'IC27':196}
INVENTARIO = dict(zip(COLECCIONES, (254,247,258,249,261,51,261,0,0,261,84,263,269,102), strict=True))
# Frente a diferencias conocidas de SWU-DB se conserva SWU API. En los primeros
# siete sets con altas también se comprueban los valores contra Team Zura.
DIFERENCIAS = {
    'name': 'TWI_017 IBH_019 SEC_015 SEC_093 SEC_248 LAW_014 LAW_057 LAW_079 LAW_152 '
            'LAW_187 ASH_089 HMW_004 HMW_255',
    'power': 'TWI_012 ASH_253 HMW_006 HMW_068',
    'cost': 'TWI_054 IBH_055 HMW_263',
    'hp': 'TWI_097 TWI_113 TWI_138 TWI_244 LOF_207 LAW_156 HMW_088',
    'aspects': 'IC27_045 IC27_046 IC27_086 IC27_087 IC27_126 IC27_127 IC27_167',
}


def agrupar(cartas, colecciones=COLECCIONES):
    grupos = defaultdict(list)
    for c in sorted((c for c in cartas if c['variantType'] == 'Standard'),
                    key=lambda x: (colecciones.index(x['setCode']), x['id'])):
        grupo = grupos[identidad(c)]
        if grupo:
            base = grupo[0]
            campos = ['arena','cost','isUnique','doubleSided']
            if base['id'] not in ('SOR_T001','SOR_T002'):
                campos += ['power','hp','type2']
            exigir(all(base[k] == c[k] for k in campos)
                   and all(sorted(base[k]) == sorted(c[k]) for k in ('traits','keywords','aspects')),
                   'Revisar reimpresión ' + c['id'])
        grupo.append(c)
    return grupos


def solo_ingles(c, db):
    def modificador(k):
        return int(db[k]) if c['type'] == 'Upgrade' and db.get(k) is not None else None
    return dict(front_image_url={'en': c['frontImageUrl']}, back_image_url={'en': c['backImageUrl']},
                upgrade_power=modificador('Power'), upgrade_hp=modificador('HP'))


def preparar(carpeta):
    def leer(nombre):
        return json.loads((carpeta / (nombre + '.json')).read_bytes())

    api = leer('api')
    cartas = [c for c in api['cards'] if c['variantType'] == 'Standard']
    exigir(Counter(c['setCode'] for c in cartas) == ESTANDAR, 'Revisar sets y cantidades')
    for campo in ('id', 'externalUid'):
        exigir(len({c[campo] for c in cartas}) == len(cartas), 'Identificador duplicado ' + campo)
    grupos = agrupar(cartas)
    exigir(Counter(g[0]['setCode'] for g in grupos.values()) == Counter(INVENTARIO),
           'Revisar recuento de identidades')
    alias = {c['id'].replace('_','-'):g[0]['id'].replace('_','-')
             for g in grupos.values() for c in g[1:]}
    exigir(alias == REIMPRESIONES, 'Revisar equivalencias de códigos')
    zura = leer('zura')
    datos = {str(c['api_id']):c for c in zura}
    exigir(len(zura) == len(datos), 'Duplicados en Team Zura')
    contraste = [c for s in COLECCIONES if s not in PILOTO and INVENTARIO[s]
                 for c in leer(s)['data']]
    db = {str(c['cid']):c for c in contraste}
    exigir(len(db) == len(contraste), 'Duplicados en SWU-DB')
    filas = {k: [] for k in TABLAS}
    esperadas = {}
    diferencias = []
    for key, grupo in grupos.items():
        c = grupo[0]
        esperadas[key] = (c['id'].replace('_','-'), str(uuid.uuid5(uuid.NAMESPACE_URL,'swu:piloto:'+key)))
        if c['setCode'] in PILOTO:
            continue
        for copia in grupo:
            k = copia['externalUid']
            if k not in datos:
                exigir(copia['setCode'] in ('HMW','IC27'), 'Falta Team Zura ' + copia['id'])
                datos[k] = solo_ingles(copia, db[k])
        k = c['externalUid']
        exigir(db[k]['Set'] == c['setCode'], 'Set incorrecto ' + c['id'])
        t = datos[k]
        if 'name' in t:
            idiomas = ('en','es')
            diferencias.extend(contrastar(c, t, db[k]))
        else:
            idiomas = ('en',)
            diferencias.extend(contrastar_db(c, db[k]))
        agregar_grupo(filas, grupo, datos, api['meta']['exportedAt'], idiomas)
    for ref, campo, a, b in diferencias:
        exigir(ref in DIFERENCIAS.get(campo,'').split(), f'Revisar {ref} {campo} {a} / {b}')
    exigir(all(t['imagen_anverso_url'] for t in filas['swu_texto']), 'Falta imagen de anverso')
    return filas, esperadas, diferencias


def inventario(conn):
    return {k:(ref,uid) for k,ref,uid in conn.execute(
        'SELECT clave_juego,codigo_ref,carta_id::text FROM public.swu_carta')}


def pendientes(filas, esperadas, actual):
    exigir(all(esperadas.get(k) == v for k,v in actual.items()), 'El catálogo contiene otras identidades')
    altas = {c['carta_id'] for c in filas['swu_carta'] if c['clave_juego'] not in actual}
    exigir(len(actual) + len(altas) == len(esperadas), 'Falta parte del piloto original')
    return {tabla: [r for r in filas[tabla] if r['carta_id'] in altas] for tabla in TABLAS}


def insertar(conn, filas, esperadas):
    conn.execute("SET LOCAL lock_timeout = '8s'")
    conn.execute("SET LOCAL statement_timeout = '60s'")
    conn.execute('SELECT pg_advisory_xact_lock(31841230)')
    exigir(conn.execute("SELECT 1 FROM public.banlist_juegos WHERE id='star_wars_unlimited'").fetchone(),
           'No se encontró el juego en la base del proyecto')
    actual = inventario(conn)
    lote = pendientes(filas, esperadas, actual)
    ids = [r['carta_id'] for r in lote['swu_carta']]
    for tabla in TABLAS:
        if not lote[tabla]:
            continue
        datos = json.dumps(lote[tabla], ensure_ascii=False)
        origen = f'SELECT * FROM jsonb_populate_recordset(NULL::public.{tabla}, %s::jsonb)'
        n = conn.execute(f'INSERT INTO public.{tabla} {origen}', (datos,)).rowcount
        exigir(n == len(lote[tabla]), 'Carga incompleta en ' + tabla)
        distinto = conn.execute(f"""
            WITH lote AS ({origen}),
            guardado AS (SELECT * FROM public.{tabla} WHERE carta_id = ANY(%s::uuid[]))
            SELECT EXISTS ((TABLE lote EXCEPT TABLE guardado)
                           UNION ALL (TABLE guardado EXCEPT TABLE lote))
            """, (datos, ids)).fetchone()[0]
        exigir(not distinto, 'Contenido inesperado en ' + tabla)
    exigir(inventario(conn) == esperadas, 'El inventario final no coincide')
    return lote


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('carpeta', type=Path)
    parser.add_argument('--aplicar', action='store_true')
    parser.add_argument('--env', type=Path)
    args = parser.parse_args()
    filas, esperadas, diferencias = preparar(args.carpeta)
    if args.aplicar:
        from dotenv import dotenv_values
        import psycopg
        url = (dotenv_values(args.env) if args.env else os.environ).get('DATABASE_URL')
        exigir(url, 'Falta DATABASE_URL')
        try:
            with psycopg.connect(url, connect_timeout=15) as conn:
                filas = insertar(conn, filas, esperadas)
        except psycopg.Error as error:
            raise SystemExit(f'Error PostgreSQL {type(error).__name__} ({error.sqlstate})') from None
    print(json.dumps(dict(aplicado=args.aplicar, estandar=ESTANDAR, inventario=INVENTARIO,
                          lote=Counter(r['codigo_ref'].split('-')[0] for r in filas['swu_carta']),
                          tablas={k:len(v) for k,v in filas.items()}, contraste=diferencias),
                     ensure_ascii=False))


if __name__ == '__main__':
    main()
