"""Lectura de la base pública de cartas de FFG. No descarga imágenes."""
from datetime import date
import html
import json
import re
import time

import requests

from imagenes_swu import url_cdn
from scripts.importar_swu import exigir, normal, crear_texto

BASE = 'https://back.starwarsunlimited.com/api/card-database/'
WEB = 'https://www.starwarsunlimited.com/es/card/'
ICONOS = {'exhaust': 'Agotar', 'heroism': 'Heroísmo', 'villainy': 'Villanía',
          'aggression': 'Agresividad', 'command': 'Mando', 'vigilance': 'Vigilancia',
          'cunning': 'Astucia'}
# El listado público omite las fichas. El título se comprueba en dos cartas que la crean.
FICHAS = {'HMW_T002': ('Weakness', 'Debilidad', ('HMW_002', 'HMW_003')),
          'HMW_T003': ('Beast', 'Bestia', ('HMW_010', 'HMW_038'))}


def plano(valor):
    def icono(m):
        k = m[1]
        if re.fullmatch('cost_[0-9]+', k):
            n = k[5:]
            return ' ' + n + (' recurso ' if n == '1' else ' recursos ')
        exigir(k in ICONOS, 'Símbolo desconocido en el catálogo')
        return ' ' + ICONOS[k] + ' '

    s = re.sub(r'<i [^>]*data-icon="([^"]+)"[^>]*>[^<]*</i>', icono, valor or '')
    s = re.sub(r'</(?:p|li)>|<br\s*/?>', '\n', s)
    s = re.sub(r'</?(?:p|em|strong|div|ul|li|span)(?: [^>]*)?>', '', s)
    exigir(not re.search(r'<[!/?a-zA-Z]', s), 'Formato HTML no reconocido')
    lineas = [' '.join(l.split()) for l in html.unescape(s).splitlines()]
    return re.sub(r' +([,.;:\]])|\[ +', lambda m: m[1] or '[',
                  '\n'.join(filter(None, lineas))) or None


def descargar(sesion, ruta, url, **params):
    for intento in range(3):
        try:
            r = sesion.get(url, params=params, timeout=(10, 70), allow_redirects=False)
            r.raise_for_status()
            datos = r.json()
            ruta.write_bytes(r.content)
            return datos
        except requests.RequestException as error:
            if intento == 2 or getattr(error.response, 'status_code', 0) in (401, 403, 404):
                raise
            time.sleep(5 * (intento + 1))


def leer(p, nombre):
    return json.loads((p / (nombre + '.json')).read_bytes())


def catalogo(p, sesion=None):
    """Una captura completa y consistente, incluidas las tres paginaciones."""
    vistos = {}
    totales = {}
    for pagina in range(1, 101):
        nombre = f'es-{pagina}'
        d = (descargar(sesion, p / (nombre + '.json'), BASE + 'cards', locale='es',
                       cardLocale='es', page=pagina, limit=100) if sesion else leer(p, nombre))
        exigir(set(d) == {'leaders', 'bases', 'other'}, 'Estructura de catálogo inesperada')
        for grupo, datos in d.items():
            total = totales.setdefault(grupo, datos['totalDocs'])
            exigir(total == datos['totalDocs'] and datos['page'] == pagina and datos['limit'] == 100
                   and len(datos['docs']) == max(0, min(100, total - 100 * (pagina - 1))),
                   'Paginación incompleta o cambiante')
            for v in datos['docs']:
                if v['variantType']['slug'] != 'standard':
                    continue
                codigo = v['set']['code']
                exigir(re.fullmatch('[A-Z][A-Z0-9]{1,6}', codigo), 'Set inválido')
                ref = f"{codigo}_{int(v['cardNumber']):03d}"
                exigir(ref not in vistos and re.fullmatch('[a-f0-9]{24}', v['card']['id']),
                       'Identificador editorial ambiguo ' + ref)
                vistos[ref] = v
        if max(totales.values()) <= 100 * pagina:
            return vistos
        if sesion:
            time.sleep(.5)
    raise ValueError('Catálogo incompleto')


def publicada(v, hoy):
    fecha = v['set'].get('releaseDate')
    return bool(fecha and date.fromisoformat(fecha[:10]) <= hoy)


def comprobar(c, v):
    a = v['card']
    exigir(v['set']['code'] == c['setCode'] and int(c['cardNumber']) == v['cardNumber']
           and (not c['externalUid'] or str(v.get('legacyUid')) == c['externalUid'])
           and a['types'][0]['slug'] == c['type'].lower(), 'Identidad distinta ' + c['id'])
    for k in ('cost', 'power', 'hp'):
        dato = a.get(k)
        if k == 'cost' and dato is None:
            dato = a['reverse'].get(k)
        exigir(c[k] is None or dato == c[k], 'Revisar ' + k + ' ' + c['id'])


def imagen(cara):
    ruta = (cara.get('cardImage') or {}).get('url', '').replace(' ', '%20')
    exigir(url_cdn(ruta), 'Imagen editorial fuera del CDN permitido')
    return ruta


def espanol(c, uid, oficiales):
    ref = c['id']
    if ref in FICHAS:
        en, nombre, fuentes = FICHAS[ref]
        exigir(c['name'] == en and 'Token' in c['type'] and not c['frontText'],
               'Cambio en la ficha ' + ref)
        for codigo in fuentes:
            v = oficiales[codigo]
            exigir(v['locale'] == 'es' and 'ficha de ' + nombre in plano(v['card']['abilityText_html']),
                   'Comprobar el nombre de ' + ref)
        t = {'name': {'es': nombre}}
        fuente = WEB + oficiales[fuentes[0]]['card']['id']
    else:
        v = oficiales[ref]
        comprobar(c, v)
        a = v['card']
        exigir(v['locale'] == 'es' and (not c['subtitle'] or a.get('subtitle')),
               'Falta traducción ' + ref)
        # Algunos registros de una sola cara incluyen HTML residual en reverse.
        t = {k: {'es': valor} for k, valor in {
            'name': a['title'], 'subtitle': a.get('subtitle'),
            'rules_text': plano(a.get('abilityText_html')),
            'deploy_box': plano(a['reverse'].get('abilityText_html')) if c['doubleSided'] else None,
            'epic_action': plano(a.get('auxiliaryText_html')),
            'front_image_url': imagen(v),
            'back_image_url': imagen(v['reverse']) if c['doubleSided'] else None}.items()}
        fuente = WEB + a['id']
    fila = crear_texto(c, t, uid, 'es')
    fila['fuente'] = fuente
    return fila


def detalle_carta(p, v, lang, sesion=None):
    ident = v['card']['id']
    nombre = lang + '-' + ident
    ruta = p / (nombre + '.json')
    if sesion and not ruta.exists():
        descargar(sesion, ruta, BASE + 'card/' + ident, locale=lang, cardLocale=lang)
        time.sleep(.5)
    d = leer(p, nombre)
    exigir(d['card']['id'] == ident and d['locale'] == lang, 'Detalle incorrecto ' + ident)
    return d['card']


def notas_oficiales(p, v, sesion=None):
    """Solo emparejar la misma nota de la misma carta con la misma fecha."""
    ident = v['card']['id']
    notas = {}
    for lang in ('en', 'es'):
        bloque = detalle_carta(p, v, lang, sesion)['cardNotes']
        exigir(not bloque['hasNextPage'], 'Notas incompletas ' + ident)
        notas[lang] = {n['id']: n for n in bloque['docs']}
        exigir(len(notas[lang]) == len(bloque['docs']), 'Nota duplicada')
    resultado = {}
    for k, n in notas['en'].items():
        es = notas['es'].get(k)
        if (es and es['date'] == n['date'] and es['noteType'] == n['noteType'] == 'ruling'
                and all(ident in x['cards'] for x in (n, es))):
            texto = plano(es['noteText_html'])
            if texto and normal(texto) != normal(n['noteTextPlain']):
                resultado[normal(n['noteTextPlain'])] = (texto, n['date'][:10], WEB + ident)
    return resultado
