"""Piloto SWU. Previsualización local por defecto. Sin llamadas a modelos."""
import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import html
import json
import os
from pathlib import Path
import re
import sys
import unicodedata
import urllib.request
import uuid

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from imagenes_swu import url_cdn

PILOTO = {'SOR': 254, 'SHD': 264, 'JTL': 266}
IDENTIDADES = 759
ZURA = 'https://raw.githubusercontent.com/Team-Zura/swu-cards-json/main/data/v1/all-cards.json'
API = 'https://api.swuapi.com/'
URLS = {'api': API + 'export/all', 'zura': ZURA,
        **{s.lower(): 'https://api.swu-db.com/cards/' + s.lower() for s in PILOTO}}
# Diferencias revisadas en los duplicados. Se conservan las notas de ambas fuentes.
REVISADOS = {
    'SOR_T001': {'type2'}, 'SOR_117': {'frontText'}, 'SOR_215': {'frontText', 'rules'},
    'SOR_220': {'rules'}, 'SOR_227': {'frontText', 'rules'}, 'SOR_033': {'rules'},
    'SOR_068': {'frontText'},
}
# Las enmiendas completas se aplican solo a la zona indicada.
ZONAS = {'JTL_047': 'anverso', 'JTL_086': 'accion_epica', 'SHD_012': 'reverso',
         'SHD_163': 'anverso', 'SHD_204': 'anverso', 'SHD_226': 'anverso',
         'SOR_088': 'anverso', 'TWI_096': 'rasgos', 'LAW_045': 'nombre',
         'LOF_010': 'reverso',
         **dict.fromkeys(('TWI_005','TWI_072','TWI_211','TWI_255','SEC_033','SEC_245',
                          'SEC_260','LAW_084','ASH_035','ASH_108','ASH_179','ASH_248'), 'anverso')}
TABLAS = ('swu_carta', 'swu_texto', 'swu_aspecto', 'swu_nota')
# Las fichas fechadas de Team Zura y SWU.FAN coinciden en la aclaración de 31/10/2025.
SUPERADAS = {'SOR_138': 'The chosen unit can still gain new abilities',
             'SOR_140': 'The chosen unit can still gain Sentinel'}
CONTRASTE_REVISADO = {('JTL_222', 'name'), ('SHD_118', 'name'), ('SOR_238', 'name'),
                       ('SHD_165', 'cost'), ('SOR_215', 'type'), ('SHD_214', 'hp'),
                       ('SHD_043', 'hp'), ('SHD_085', 'hp')}


def exigir(ok, motivo):
    if not ok:
        raise ValueError(motivo)


def normal(texto):
    return ' '.join(unicodedata.normalize('NFKC', texto or '').casefold().split())


def clave(texto):
    return ''.join(x for x in unicodedata.normalize('NFD', normal(texto))
                   if not unicodedata.combining(x))


def identidad(c):
    return json.dumps([normal(c[k]) for k in ('name', 'subtitle', 'type')], ensure_ascii=False)


def fuente(c):
    return API + 'cards/' + c['id']


def orden(c):
    return list(PILOTO).index(c['setCode']), c['id']


def comparar(base, otra):
    cambios = set()
    for k in ('type2', 'arena', 'cost', 'power', 'hp', 'aspects', 'traits', 'isUnique',
              'doubleSided', 'frontText', 'backText', 'deployBox', 'epicAction', 'rules'):
        def valor(v):
            if isinstance(v, list):
                return sorted(v)
            return normal(v) if isinstance(v, str) else v
        if valor(base[k]) != valor(otra[k]):
            cambios.add(k)
    exigir(cambios <= REVISADOS.get(base['id'], set()),
           f"Revisar equivalencia {base['id']} / {otra['id']}: {sorted(cambios)}")
    return cambios


def traducciones(t):
    # Cuatro erratas comprobadas se publicaron un día después en español.
    def filas(lang):
        tabla = (t.get('rules_styled') or {}).get(lang) or ''
        return [(f.strip(), html.unescape(n).strip()) for f, n in
                re.findall(r'<tr>\s*<td>([^<]+)</td>\s*<td>(.*?)</td>\s*</tr>', tabla, re.S)]
    ingles, esp = filas('en'), filas('es')
    alineadas = len(ingles) == len(esp) and all(
        f == g or (f == '3/5/2025' and g == '3/6/2025' and
                   a.startswith('(ERRATA)') and b.startswith('(ERRATA)'))
        for (f, a), (g, b) in zip(ingles, esp))
    resultado = {}
    for i, (fecha, nota) in enumerate(ingles):
        dia = datetime.strptime(fecha, '%m/%d/%Y').date().isoformat()
        resultado[normal(nota)] = (dia, esp[i][1] if alineadas else None)
    return resultado


def correcciones(c, idioma, zonas, t):
    res = {}
    for nota in c['additionalRulings']:
        if not nota.startswith('(ERRATA)') or 'Templating update:' in nota:
            continue
        codigo = c['id']
        zona = ZONAS.get(codigo)
        exigir(zona and zona not in res, f'Revisar enmienda {codigo}')
        if idioma == 'es':
            nota = traducciones(t).get(normal(nota), (None, None))[1]
            if not nota or not nota.startswith('(ERRATA)'):
                continue
        texto = nota.removeprefix('(ERRATA)').strip()
        if codigo in ('LOF_010', 'ASH_035', 'ASH_179'):
            marca = 'On Attack:' if idioma == 'en' else 'Al atacar:'
            antes, sep, _ = zonas[zona].partition(marca)
            exigir(antes and sep and texto.startswith(marca), 'Revisar ataque ' + codigo)
            texto = antes + texto
        if codigo == 'SEC_033':
            _, sep, despues = zonas[zona].partition('\n')
            exigir(sep and despues.startswith(('Plot', 'Treta')), 'Revisar Treta')
            texto += sep + despues
        if codigo == 'LAW_084':
            original = 'Return this unit to your hand' if idioma == 'en' else 'Devuelve esta unidad a tu mano'
            exigir(zonas[zona].count(original) == 1, 'Revisar Krrsantan')
            texto = zonas[zona].replace(original, texto.rstrip('.').strip('"«»'))
        if zona == 'nombre':
            exigir('Zeb Orrelios' in texto, 'Revisar nombre ' + codigo)
            texto = 'Zeb Orrelios'
        if zona == 'rasgos':
            exigir("twi'lek" in normal(texto), 'Revisar rasgos ' + codigo)
            texto = texto.split(':', 1)[1].strip()
        if codigo == 'JTL_086':
            marca = 'When played as an upgrade:' if idioma == 'en' else 'Cuando se juegue como mejora:'
            antes, sep, _ = zonas[zona].partition(marca)
            exigir(sep, 'Revisar pilotaje')
            texto = antes + texto
        if codigo == 'SHD_204':
            _, sep, despues = zonas[zona].partition('Smuggle [' if idioma == 'en' else 'Contrabando [')
            exigir(sep, 'Revisar contrabando')
            texto += '\n' + sep + despues
        res[zona] = texto
        if zona == 'reverso' and zonas['reverso'] == zonas['despliegue']:
            res['despliegue'] = texto
    return res


def crear_texto(c, t, uid, idioma):
    def imagen(campo):
        valor = (t.get(campo) or {}).get(idioma)
        exigir(not valor or url_cdn(valor), 'URL de imagen no válida en ' + c['id'])
        return valor or None

    def campo(en, es):
        return c[en] if idioma == 'en' else (t.get(es) or {}).get('es') or None
    nombre, sub = campo('name', 'name'), campo('subtitle', 'subtitle')
    if idioma == 'es' and c['id'] == 'SOR_010' and sub:
        sub = sub.replace('Oscuiro', 'Oscuro')
    zonas = {'anverso': campo('frontText', 'rules_text'),
             'reverso': campo('backText', 'deploy_box'),
             'despliegue': campo('deployBox', 'deploy_box'),
             'accion_epica': campo('epicAction', 'epic_action')}
    exigir(nombre and all(not c[k] or zonas[l] for k, l in
           [('frontText', 'anverso'), ('backText', 'reverso'), ('epicAction', 'accion_epica')]),
           'Falta texto en ' + c['id'])
    return dict(carta_id=uid, idioma=idioma, nombre=nombre, subtitulo=sub, revision=1,
                nombre_clave=clave(nombre), subtitulo_clave=clave(sub), **zonas,
                correcciones=correcciones(c, idioma, zonas, t),
                imagen_anverso_url=imagen('front_image_url'),
                imagen_reverso_url=imagen('back_image_url') if c['doubleSided'] else None,
                fuente=fuente(c) if idioma == 'en' else ZURA)


def notas(grupo, zura, uid):
    por_texto = {}
    for c in grupo:
        traduccion = traducciones(zura[c['externalUid']])
        for n in c['additionalRulings']:
            if c['id'] in SUPERADAS and n.startswith(SUPERADAS[c['id']]):
                exigir(any(f == '2025-10-31' and "can't gain" in normal(nueva)
                           for nueva in c['additionalRulings']
                           for f, _ in [traduccion.get(normal(nueva), (None, None))]),
                       'Falta la aclaración sustitutiva de ' + c['id'])
                continue
            llave = normal(n)
            fecha, es = traduccion.get(llave, (None, None))
            if llave in por_texto and (por_texto[llave]['texto_es'] or not es):
                continue
            errata = n.startswith('(ERRATA)')
            zona = None
            if errata:
                zona = 'terminologia' if 'Templating update:' in n else ZONAS[c['id']]
            por_texto[llave] = dict(
                nota_id=str(uuid.uuid5(uuid.UUID(uid), llave)), carta_id=uid,
                categoria='errata' if errata else 'aclaracion', zona=zona,
                texto_en=n.strip(), texto_es=es, fuente=fuente(c), publicada=fecha,
                verificacion='contrastada' if fecha else 'importada')
    return list(por_texto.values())


def contrastar(c, t, otra):
    exigir(normal(c['name']) == normal(t['name']['en']) and
           normal(c['subtitle']) == normal((t['subtitle'] or {}).get('en')) and
           all(c[k] == t[k] for k in ('cost', 'power', 'hp')) and
           (c['type'] == t['type'] or ('Token' in c['type'].split() and t['type'] == 'Token')),
           'Discrepancia con Team Zura en ' + c['id'])
    return contrastar_db(c, otra)


def contrastar_db(c, otra):
    delta = []
    for k, campo in [('name','Name'), ('cost','Cost'), ('type','Type'),
                     ('hp','HP'), ('power','Power'), ('aspects','Aspects')]:
        v, w = c[k], otra.get(campo)
        if v is None:
            continue
        if isinstance(v, list):
            v, w = sorted(v), sorted(w or [])
        if normal(str(v)) != normal(str(w)):
            delta.append([c['id'], k, v, w])
    return delta


def preparar(origen, zura, contraste):
    grupos = defaultdict(list)
    diferencias = []
    cartas = [c for c in origen['cards'] if c['setCode'] in PILOTO and c['variantType'] == 'Standard']
    exigir(Counter(c['setCode'] for c in cartas) == PILOTO, 'Colecciones incompletas o distintas del piloto')
    for campo in ('externalUid', 'id'):
        exigir(len({c[campo] for c in cartas}) == len(cartas), 'Identificador repetido: ' + campo)
    for c in cartas:
        k = c['externalUid']
        exigir(k in zura and k in contraste, 'Falta contraste ' + c['id'])
        diferencias.extend(contrastar(c, zura[k], contraste[k]))
        grupos[identidad(c)].append(c)
    exigir(len(grupos) == IDENTIDADES, 'Ha cambiado la cantidad de identidades. Revisar antes de cargar.')
    filas = {k: [] for k in TABLAS}
    revisiones = []
    for key, grupo in sorted(grupos.items()):
        grupo.sort(key=orden)
        c = grupo[0]
        for otra in grupo[1:]:
            delta = comparar(c, otra)
            if delta:
                revisiones.append([c['id'], otra['id'], sorted(delta)])
        agregar_grupo(filas, grupo, zura, origen['meta']['exportedAt'])
    return filas, dict(entrada=len(cartas), revisiones=revisiones, contraste=diferencias)


def agregar_grupo(filas, grupo, zura, fecha, idiomas=('en', 'es')):
    c = grupo[0]
    key = identidad(c)
    t = zura[c['externalUid']]
    uid = str(uuid.uuid5(uuid.NAMESPACE_URL, 'swu:piloto:' + key))
    textos = [crear_texto(c, t, uid, idioma) for idioma in idiomas]
    rasgos = textos[0]['correcciones'].get('rasgos')
    filas['swu_carta'].append(dict(
        carta_id=uid, clave_juego=key, codigo_ref=c['id'].replace('_', '-'),
        tipo=c['type'], tipo_secundario=c['type2'], arena=c['arena'], coste=c['cost'],
        fuerza=c['power'], vida=c['hp'], fuerza_mejora=t['upgrade_power'], vida_mejora=t['upgrade_hp'],
        rasgos=rasgos.split(', ') if rasgos else c['traits'], palabras_clave=c['keywords'],
        unica=c['isUnique'], doble_cara=c['doubleSided'], fuente=fuente(c),
        consultado=fecha[:10], revision=1))
    filas['swu_texto'].extend(textos)
    for aspecto, cantidad in sorted(Counter(c['aspects']).items()):
        filas['swu_aspecto'].append(dict(carta_id=uid, aspecto=aspecto, cantidad=cantidad))
    filas['swu_nota'].extend(notas(grupo, zura, uid))


def leer_fuentes(carpeta, descargar):
    huellas = {}
    def leer(k):
        ruta = carpeta / (k + '.json')
        if descargar:
            with urllib.request.urlopen(URLS[k], timeout=60) as resp:
                contenido = resp.read()
            datos = json.loads(contenido)
            ruta.write_bytes(contenido)
        else:
            contenido = ruta.read_bytes()
            datos = json.loads(contenido)
        huellas[k] = hashlib.sha256(contenido).hexdigest()
        return datos
    if descargar:
        carpeta.mkdir(exist_ok=True, parents=True)
        exigir(not any((carpeta / (k + '.json')).exists() for k in URLS),
               'Usa una carpeta nueva para conservar la captura anterior.')
    origen = leer('api')
    ids = {c['externalUid'] for c in origen['cards']
           if c['setCode'] in PILOTO and c['variantType'] == 'Standard'}
    def indice(filas, campo):
        resultado = {}
        for fila in filas:
            k = str(fila[campo])
            if k in ids:
                exigir(k not in resultado, 'Más de una coincidencia por ' + campo)
                resultado[k] = fila
        return resultado
    zura = indice(leer('zura'), 'api_id')
    contraste = indice((c for s in PILOTO for c in leer(s.lower())['data']), 'cid')
    filas, informe = preparar(origen, zura, contraste)
    informe['imagenes'] = {
        idioma: {cara: sum(bool(t[f'imagen_{cara}_url']) for t in filas['swu_texto']
                           if t['idioma'] == idioma) for cara in ('anverso', 'reverso')}
        for idioma in ('es', 'en')}
    informe.update(sha256=huellas, exportacion=origen['meta']['exportedAt'],
                   totales={k: len(v) for k, v in filas.items()},
                   notas_es=sum(bool(n['texto_es']) for n in filas['swu_nota']),
                   categorias=dict(Counter(n['categoria'] for n in filas['swu_nota'])),
                   cartas_corregidas=len({t['carta_id'] for t in filas['swu_texto'] if t['correcciones']}))
    return filas, informe


def insertar(conn, filas):
    # TABLAS es una constante interna. Los valores viajan como parámetros.
    conn.execute("SET LOCAL lock_timeout = '8s'")
    conn.execute("SET LOCAL statement_timeout = '60s'")
    conn.execute("SELECT pg_advisory_xact_lock(31841230)")
    exigir(conn.execute("SELECT 1 FROM public.banlist_juegos WHERE id='star_wars_unlimited'").fetchone(),
           'No se encontró el juego en la base del proyecto')
    conn.execute(Path(__file__).with_name('swu_piloto.sql').read_text(encoding='utf-8'))
    resultado = {}
    ids = [r['carta_id'] for r in filas['swu_carta']]
    for tabla in TABLAS:
        datos = json.dumps(filas[tabla], ensure_ascii=False)
        lote = f"SELECT * FROM jsonb_populate_recordset(NULL::public.{tabla}, %s::jsonb)"
        conflicto = 'ON CONFLICT DO NOTHING'
        if tabla == 'swu_texto':
            # Completar únicamente las URL nuevas. Las divergencias en datos ya
            # existentes deben abortar toda la operación al comparar los lotes.
            conflicto = """ON CONFLICT (carta_id, idioma) DO UPDATE SET
                imagen_anverso_url=COALESCE(actual.imagen_anverso_url, EXCLUDED.imagen_anverso_url),
                imagen_reverso_url=COALESCE(actual.imagen_reverso_url, EXCLUDED.imagen_reverso_url)
                WHERE (actual.imagen_anverso_url IS NULL AND EXCLUDED.imagen_anverso_url IS NOT NULL)
                   OR (actual.imagen_reverso_url IS NULL AND EXCLUDED.imagen_reverso_url IS NOT NULL)"""
        resultado[tabla] = conn.execute(
            f"INSERT INTO public.{tabla} AS actual {lote} {conflicto}", (datos,)).rowcount
        # Dos diferencias de conjuntos detectan tanto colisiones como filas sobrantes.
        distinto = conn.execute(f"""
            WITH lote AS ({lote}),
            guardado AS (SELECT * FROM public.{tabla} WHERE carta_id = ANY(%s::uuid[]))
            SELECT EXISTS ((TABLE lote EXCEPT TABLE guardado)
                           UNION ALL (TABLE guardado EXCEPT TABLE lote))
            """, (datos, ids)).fetchone()[0]
        exigir(not distinto, 'El contenido ya existente difiere del piloto en ' + tabla)
    return resultado


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('carpeta', type=Path, help='Captura local fuera del repositorio')
    parser.add_argument('--descargar', action='store_true', help='Descargar en una carpeta nueva')
    parser.add_argument('--aplicar', action='store_true', help='Crear y cargar el piloto de forma atómica')
    parser.add_argument('--env', type=Path, help='Archivo local con DATABASE_URL')
    args = parser.parse_args()
    filas, informe = leer_fuentes(args.carpeta, args.descargar)
    if args.aplicar:
        from dotenv import dotenv_values
        import psycopg
        exigir({(c,k) for c,k,_,_ in informe['contraste']} <= CONTRASTE_REVISADO,
               'Aparecen discrepancias nuevas con SWU-DB. Revisar la previsualización.')
        url = (dotenv_values(args.env) if args.env else os.environ).get('DATABASE_URL')
        exigir(url, 'Falta DATABASE_URL')
        try:
            with psycopg.connect(url, connect_timeout=15) as conn:
                informe['insertadas_o_completadas'] = insertar(conn, filas)
        except psycopg.Error as error:
            raise SystemExit(f'Error PostgreSQL: {type(error).__name__} ({error.sqlstate})') from None
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
