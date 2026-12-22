"""Mantenimiento incremental de SWU. Simula salvo petición expresa de escritura."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import sys
import tempfile
import uuid

import psycopg
from psycopg.rows import dict_row
import requests
from dotenv import dotenv_values

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from codigos_swu import COLECCIONES, REIMPRESIONES
from scripts.ampliar_swu import agrupar, ESTANDAR, solo_ingles
from scripts.catalogo_swu import (catalogo, comprobar, descargar, detalle_carta, espanol,
                                 FICHAS, leer, notas_oficiales, plano, publicada)
from scripts.importar_swu import (API, SUPERADAS, TABLAS, agregar_grupo, exigir,
                                  fuente, normal, ZONAS)

TABLA_REF = """CREATE TABLE IF NOT EXISTS public.swu_referencia (
    codigo text PRIMARY KEY, carta_id uuid NOT NULL REFERENCES public.swu_carta)"""


def canon(t):
    return normal(t).translate(str.maketrans('“”‘’', '""' + "''"))


def referencia(c):
    return c['id'].replace('_', '-')


def seleccionar(api, of, hoy):
    """Descarta adelantos. Compara los recuentos en los dos sentidos antes de dar altas."""
    todas = Counter(c['setCode'] for c in api['cards'])
    totales = {s['code']: s['total_cards'] for s in api['sets']}
    sets = defaultdict(list)
    for c in api['cards']:
        if c['variantType'] == 'Standard':
            exigir((c['setCode'] in COLECCIONES or re.fullmatch(r'[A-Z]{2,3}\d{0,2}', c['setCode']))
                   and c['id'] == c['setCode'] + '_' + ('T' if '_T' in c['id'] else '')
                   + str(int(c['cardNumber'])).zfill(3), 'Referencia no admitida')
            sets[c['setCode']].append(c)
    exigir(all(len(sets[s]) == n for s, n in ESTANDAR.items()), 'Cambió el inventario histórico')
    nuevos, espera = [], {}
    for s in sorted(sets.keys() - set(COLECCIONES)):
        oficiales = {k for k, v in of.items() if v['set']['code'] == s and publicada(v, hoy)}
        refs = {c['id'] for c in sets[s] if '_T' not in c['id']}
        if not oficiales or oficiales != refs or totales.get(s) != todas[s]:
            espera[s] = 'Sin fecha efectiva o catálogo incompleto'
            continue
        nuevos.append(s)
    orden = (*COLECCIONES, *nuevos)
    cartas = [c for s in orden for c in sets[s]]
    exigir(len({c['id'] for c in cartas}) == len(cartas), 'Código duplicado')
    return agrupar(cartas, orden), nuevos, espera


def estado(conn):
    cartas = {r['clave_juego']: r for r in conn.execute(
        'SELECT clave_juego,carta_id::text,codigo_ref FROM public.swu_carta')}
    textos = {(r['uid'], r['idioma']): r for r in conn.execute(
        'SELECT carta_id::text AS uid,idioma,anverso,reverso,despliegue,accion_epica,'
        'correcciones FROM public.swu_texto')}
    notas = {(r['uid'], canon(r['texto_en'])): r for r in conn.execute(
        'SELECT carta_id::text AS uid,nota_id::text,texto_en,texto_es,publicada::text,'
        'vigente_hasta FROM public.swu_nota')}
    alias = {}
    if conn.execute("SELECT to_regclass('public.swu_referencia') AS t").fetchone()['t']:
        alias = {r['codigo']: r['uid'] for r in conn.execute(
            'SELECT codigo,carta_id::text AS uid FROM public.swu_referencia')}
    return cartas, textos, notas, alias


def contrastes(p, nuevos, sesion):
    datos = {}
    for s in nuevos:
        d = (descargar(sesion, p / (s + '.json'), 'https://api.swu-db.com/cards/' + s.lower())
             if sesion else leer(p, s))
        exigir(len(d['data']) == d['total_cards'], 'Contraste incompleto de ' + s)
        for v in d['data']:
            ref = s + '_' + str(v['Number']).upper().zfill(3)
            exigir(v['Set'] == s and ref not in datos, 'Contraste ambiguo ' + ref)
            datos[ref] = v
    return datos


def validar_nueva(c, of, db):
    ref = c['id']
    b = db[ref]
    exigir(normal(b['Name']) == normal(c['name']) and
           normal(b.get('Subtitle')) == normal(c.get('subtitle')) and
           (not c['externalUid'] or str(b.get('cid')) == c['externalUid']),
           'Revisar identidad ' + ref)
    if '_T' not in ref:
        comprobar(c, of[ref])
        exigir({a['slug'] for a in of[ref]['card']['aspects']} ==
               {normal(x) for x in c['aspects']}, 'Revisar aspectos ' + ref)
    else:
        exigir('Token' in c['type'], 'Revisar tipo ' + ref)
    for k, campo in [('cost', 'Cost'), ('hp', 'HP'), ('power', 'Power')]:
        if c[k] is not None:
            exigir(str(c[k]) == str(b.get(campo)), 'Revisar estadística ' + ref)


def enmienda(texto, ficha, oficial):
    """Solo una zona completa e inequívoca, cotejada con el texto editorial vigente."""
    cuerpo = re.sub(r'^\(errata\)\s*', '', texto, flags=re.I)
    zonas = {'anverso': plano(oficial.get('abilityText_html')),
             'accion_epica': plano(oficial.get('auxiliaryText_html')),
             'reverso': plano((oficial.get('reverse') or {}).get('abilityText_html'))}
    candidatas = [k for k, v in zonas.items() if v and ficha.get(k) and canon(v) == canon(cuerpo)]
    if len(candidatas) != 1:
        return None, {}
    zona = candidatas[0]
    claves = [zona]
    if zona == 'reverso' and ficha['reverso'] == ficha.get('despliegue'):
        claves.append('despliegue')
    if any(k in ficha['correcciones'] and canon(ficha['correcciones'][k]) != canon(cuerpo)
           for k in claves):
        return None, {}
    return zona, {k: cuerpo for k in claves if k not in ficha['correcciones']}


def preparar(p, actual, hoy, sesion=None):
    if sesion:
        descargar(sesion, p / 'api.json', API + 'export/all')
    api = leer(p, 'api')
    of = catalogo(p, sesion)
    grupos, nuevos, espera = seleccionar(api, of, hoy)
    db = contrastes(p, nuevos, sesion)
    cartas, textos, notas, alias = actual
    exigir(cartas and cartas.keys() <= grupos.keys(), 'Faltan identidades ya publicadas')
    lote = {k: [] for k in (*TABLAS, 'swu_referencia', 'traducir', 'corregir')}
    revision = []
    vistas = set()
    activas = defaultdict(set)
    for (uid, llave), nota in notas.items():
        if not nota.get('vigente_hasta'):
            activas[uid].add(llave)
    for key, grupo in grupos.items():
        guardada = cartas.get(key)
        if guardada:
            grupo.sort(key=lambda c: referencia(c) != guardada['codigo_ref'])
        c = grupo[0]
        ref = c['id']
        uid = str(uuid.uuid5(uuid.NAMESPACE_URL, 'swu:piloto:' + key))
        if guardada:
            exigir((guardada['codigo_ref'], guardada['carta_id']) == (referencia(c), uid)
                   and (uid, 'en') in textos, 'Colisión de identidad ' + ref)
            if any(normal(c[k]) != normal(textos[uid, 'en'][zona]) for k, zona in (
                    ('frontText', 'anverso'), ('backText', 'reverso'),
                    ('deployBox', 'despliegue'), ('epicAction', 'accion_epica'))):
                revision.append(ref + ' · cambio del texto inglés')
        else:
            exigir(c['setCode'] in nuevos, 'Falta una carta histórica ' + ref)
            validar_nueva(c, of, db)
            # El campo externalUid puede venir vacío en el nuevo catálogo de FFG.
            t = solo_ingles(c, db[ref])
            for cara in ('front_image_url', 'back_image_url'):
                if t[cara]['en']:
                    t[cara]['en'] = t[cara]['en'].replace(' ', '%20')
            agregar_grupo(lote, [dict(c, additionalRulings=[])], {c['externalUid']: t},
                          hoy.isoformat(), ('en',))
        for copia in grupo[1:]:
            cod = referencia(copia)
            if cod in REIMPRESIONES:
                exigir(REIMPRESIONES[cod] == referencia(c), 'Alias histórico distinto ' + cod)
            else:
                exigir(copia['setCode'] in nuevos, 'Alias desconocido ' + cod)
                validar_nueva(copia, of, db)
                exigir(all(canon(c[k]) == canon(copia[k]) for k in
                           ('frontText', 'backText', 'epicAction', 'deployBox')),
                       'Reimpresión con texto distinto ' + cod)
                exigir(alias.get(cod, uid) == uid, 'Conflicto de referencia ' + cod)
                if cod not in alias:
                    lote['swu_referencia'].append(dict(codigo=cod, carta_id=uid))
        falta_es = (uid, 'es') not in textos
        if falta_es:
            if ref in FICHAS or (ref in of and of[ref]['locale'] == 'es'):
                # Las enmiendas se sincronizan separadamente del texto impreso.
                lote['swu_texto'].append(espanol(dict(c, additionalRulings=[]), uid, of))
            else:
                revision.append(ref + ' · español pendiente')
        origen = {}
        for copia in grupo:
            for n in copia['additionalRulings']:
                if copia['id'] in SUPERADAS and n.startswith(SUPERADAS[copia['id']]):
                    continue
                origen.setdefault(canon(n), (copia, n))
        detalle = {}
        cambios = {}
        for llave, (copia, n) in origen.items():
            par = (uid, llave)
            vistas.add(par)
            previa = notas.get(par)
            if previa and (previa['texto_es'] or previa['vigente_hasta']):
                continue
            if not previa and activas[uid] - origen.keys():
                # Evitar publicar juntas una nota anterior y su posible sustituta.
                revision.append(ref + ' · cambio de notas pendiente de revisión')
                continue
            errata = normal(n).startswith('(errata)')
            if errata and previa:
                continue
            tipo = 'errata' if errata else 'aclaracion'
            zona = None
            if errata:
                if 'Templating update:' in n:
                    zona = 'terminologia'
                else:
                    zona = ZONAS.get(copia['id'])
                    vigente = textos.get((uid, 'en'), {}).get('correcciones', {}).get(zona)
                    if not vigente or canon(vigente) != canon(n.removeprefix('(ERRATA)')):
                        zona = None
                        if ref in of and guardada:
                            comprobar(c, of[ref])
                            zona, ajuste = enmienda(n, textos[uid, 'en'],
                                                    detalle_carta(p, of[ref], 'en', sesion))
                            exigir(not cambios.keys() & ajuste.keys(), 'Erratas contradictorias ' + ref)
                            cambios.update(ajuste)
                        if not zona:
                            revision.append(copia['id'] + ' · errata pendiente de revisión')
                            continue
            trans = None
            if not errata and ref in of and of[ref]['locale'] == 'es' and (
                    not previa or falta_es or c['setCode'] in ('HMW', 'IC27', *nuevos)
                    or (p / ('es-' + of[ref]['card']['id'] + '.json')).exists()):
                if ref not in detalle:
                    detalle[ref] = notas_oficiales(p, of[ref], sesion)
                trans = detalle[ref].get(normal(n))
                if not trans:
                    etiqueta = previa['nota_id'][:8] if previa else str(uuid.uuid5(uuid.UUID(uid), llave))[:8]
                    revision.append(ref + ' · aclaración ' + etiqueta + ' conservada en inglés')
            if previa:
                if trans and previa['publicada'] in (None, trans[1]):
                    lote['traducir'].append(dict(nota_id=previa['nota_id'], texto_es=trans[0],
                                                  publicada=trans[1], fuente=trans[2]))
                continue
            lote['swu_nota'].append(dict(
                nota_id=str(uuid.uuid5(uuid.UUID(uid), normal(n))), carta_id=uid,
                categoria=tipo, zona=zona, texto_en=n.strip(), texto_es=trans[0] if trans else None,
                publicada=trans[1] if trans else None, fuente=trans[2] if trans else fuente(copia),
                verificacion='oficial' if trans else 'importada'))
        if cambios:
            lote['corregir'].append(dict(carta_id=uid, cambios=cambios))
    for par in notas.keys() - vistas:
        if not notas[par]['vigente_hasta']:
            revision.append(notas[par]['nota_id'] + ' · nota retirada o modificada')
    return lote, espera, revision


def aplicar(conn, lote, inicial):
    conn.execute("SET LOCAL lock_timeout='8s'")
    conn.execute("SET LOCAL statement_timeout='60s'")
    conn.execute('SELECT pg_advisory_xact_lock(31841230)')
    exigir(conn.execute("SELECT 1 FROM public.banlist_juegos WHERE id='star_wars_unlimited'").fetchone(),
           'Base de destino incorrecta')
    if not conn.execute("SELECT to_regclass('public.swu_referencia') AS t").fetchone()['t']:
        conn.execute(TABLA_REF)
    exigir(estado(conn) == inicial, 'Otra ejecución cambió el inventario')
    for tabla in (*TABLAS, 'swu_referencia'):
        if lote[tabla]:
            datos = json.dumps(lote[tabla])
            n = conn.execute(f"""
                WITH lote AS (SELECT * FROM jsonb_populate_recordset(NULL::public.{tabla},%s)),
                altas AS (INSERT INTO public.{tabla} TABLE lote RETURNING *)
                SELECT count(*) n FROM (TABLE altas INTERSECT TABLE lote) x
                """, (datos,)).fetchone()['n']
            exigir(n == len(lote[tabla]), 'Alta incompleta en ' + tabla)
    if lote['corregir']:
        n = conn.execute("""
            UPDATE public.swu_texto t SET correcciones=t.correcciones || e.cambios,
                revision=t.revision+1
            FROM jsonb_to_recordset(%s::jsonb) AS e(carta_id uuid,cambios jsonb)
            WHERE t.carta_id=e.carta_id AND t.idioma='en'
              AND NOT EXISTS (SELECT 1 FROM jsonb_object_keys(e.cambios) AS k WHERE t.correcciones ? k)
            """, (json.dumps(lote['corregir']),)).rowcount
        exigir(n == len(lote['corregir']), 'Conflicto al incorporar una errata')
    if lote['traducir']:
        filas = conn.execute("""
            UPDATE public.swu_nota n SET texto_es=t.texto_es, publicada=t.publicada,
                fuente=t.fuente, verificacion='oficial'
            FROM jsonb_to_recordset(%s::jsonb) AS t(nota_id uuid,texto_es text,publicada date,fuente text)
            WHERE t.nota_id=n.nota_id AND n.texto_es IS NULL AND n.vigente_hasta IS NULL
              AND (n.publicada IS NULL OR n.publicada=t.publicada) AND n.categoria='aclaracion'
            RETURNING n.nota_id::text,n.texto_es,n.publicada::text,n.fuente
            """, (json.dumps(lote['traducir']),)).fetchall()
        exigir({f['nota_id']: f for f in filas} == {f['nota_id']: f for f in lote['traducir']},
               'No se pudieron verificar las notas')


def ejecutar(url, p, descargar_datos, escribir):
    with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        inicial = estado(conn)
    hoy = datetime.now(timezone.utc).date()
    with requests.Session() as sesion:
        lote, espera, revision = preparar(p, inicial, hoy, sesion if descargar_datos else None)
    if escribir:
        with psycopg.connect(url, connect_timeout=10, row_factory=dict_row) as conn:
            aplicar(conn, lote, inicial)
    return dict(fecha=hoy.isoformat(), aplicado=escribir, filas={k: len(v) for k,v in lote.items()},
                espera=espera, revision=revision)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--captura', type=Path, help='Reutilizar carpeta local en lugar de consultar las fuentes')
    cli.add_argument('--env', type=Path, default=Path('.env'))
    cli.add_argument('--aplicar', action='store_true')
    cli.add_argument('--informe', type=Path)
    args = cli.parse_args()
    fallo = False
    try:
        if args.informe:
            args.informe.parent.mkdir(parents=True, exist_ok=True)
        url = dotenv_values(args.env)['DATABASE_URL']
        exigir(url, 'Falta la conexión al catálogo')
        with tempfile.TemporaryDirectory() as tmp:
            resultado = ejecutar(url, args.captura or Path(tmp), not args.captura, args.aplicar)
    except Exception as e:
        fallo = True
        resultado = dict(fecha=datetime.now(timezone.utc).isoformat(), error=type(e).__name__,
                         detalle=str(e)[:160] if type(e) is ValueError else 'Revisar la fuente o la conexión')
    salida = json.dumps(resultado, ensure_ascii=False, indent=2)
    if args.informe:
        args.informe.write_text(salida + '\n', encoding='utf8')
    print(salida)
    return int(fallo)


if __name__ == '__main__':
    sys.exit(main())
