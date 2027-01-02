"""Vocabulario SWU. Solo se cachea el catálogo público, nunca las consultas."""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import NamedTuple


class Concepto(NamedTuple):
    id: str
    es: str
    en: str
    regla: str
    fuente: str


def normal(texto):
    return ''.join(c for c in unicodedata.normalize('NFD', texto.casefold())
                   if not unicodedata.combining(c))


def indice(datos):
    if (datos['juego'], datos['version']) != ('star_wars_unlimited', '9.0'):
        raise ValueError('Edición de glosario desconocida')
    nombres, ids = {}, set()
    for i, fila in enumerate(datos['conceptos'], 5):
        clave = fila['id']
        if (not re.fullmatch('K-0[0-9]{2}', clave) or clave in ids
                or fila['regla'] != '7.5.'+str(i)
                or not re.fullmatch('[a-f0-9]{24}', fila['carta'])):
            raise ValueError('Revisar procedencia o referencia de '+clave)
        ids.add(clave)
        c = Concepto('SWU:9.0:'+clave, fila['es'], fila['en'], fila['regla'],
                     'https://www.starwarsunlimited.com/es/card/'+fila['carta'])
        for nombre in (c.es,c.en):
            if not nombre.isalpha() or normal(nombre) in nombres:
                raise ValueError('Término inválido o ambiguo')
            nombres[normal(nombre)] = c
    if ids != {f'K-{i:03d}' for i in range(1,18)}:
        raise ValueError('Glosario incompleto')
    return MappingProxyType(nombres)


@lru_cache(maxsize=1)
def catalogo():
    return indice(json.loads((Path(__file__).parent/'datos/glosario_swu.json').read_text('utf8')))


ALIAS = {'arrollar':'formidable', 'abrumar':'formidable'}
AMBIGUOS = set('formidable overwhelm apoyo support hidden plot exploit restore coordinate fortificar sacrificio recuperacion recompensa'.split()) | ALIAS.keys()
MARCA = re.compile(r'\b(?:con|sin|tiene|tengo|tenga|tener|gana|pierde|pierdo|perder|pierda|activa|aplica|funciona|que es|what is|hace|significa|habilidad|clave|'
                   r'with|without|has|have|having|gain|gains|loses|keyword|does|trigger|use|using)\s+(?:la |the )?["«“]*$')


def detectar(texto, *, ficha=False):
    nombres = catalogo()
    t = normal(texto)
    for m in re.finditer(r'\b[a-z]+\b', t):
        palabra = m[0]
        c = nombres.get(ALIAS.get(palabra,palabra))
        if not c:
            continue
        if palabra in AMBIGUOS:
            antes, despues = t[:m.start()], t[m.end():]
            if palabra == 'formidable' and (re.search(r'\b(?:muy|tan|very|a|an|una|es|is|parece|really)\s+$',antes)
                    or re.match(r'\s+(?:unit|opponent|player|card|rival|jugador|unidad)\b',despues)):
                if not re.search(r'\b(?:que|what)\s+(?:es|is)\s+$',antes) and 'overwhelm' not in t:
                    continue
            aislado = not antes.strip(' ¿¡"«') and not despues.strip(' ?!"»')
            equivalente = (c.en == 'Overwhelm' and
                           len(set(re.findall(r'\b(?:formidable|overwhelm|arrollar|abrumar)\b',t))) > 1)
            if palabra in ALIAS and re.match(r'\s+(?:a |al |the )', despues):
                continue
            if not (MARCA.search(antes) or equivalente or
                    (palabra not in ALIAS and (aislado or ficha or antes.endswith('=') or despues.startswith('=') or
                     re.match(r'\s*(?:\d|\(|:|¿|(?:se )?activa\b|applies\b)',despues)))):
                continue
        yield palabra,c


def conceptos(pregunta, cartas=()):
    encontrados = dict.fromkeys(c for _,c in detectar(pregunta))
    for carta in cartas or ():
        if carta.get('origen') == 'catalogo_swu':
            for cara in carta['contenido'].get('textos',{}).values():
                if isinstance(cara,dict):
                    encontrados.update(dict.fromkeys(c for _,c in detectar(cara.get('texto') or '', ficha=True)))
    return tuple(encontrados)


def ampliar(texto, conceptos):
    if not conceptos:
        return texto
    return texto+'\nSWU · equivalencias (no implican posesión): '+', '.join(
        c.es+'='+c.en for c in conceptos)


def equivalencia(texto, *, hilo_swu=False):
    """Solo comparaciones completas entre términos de una misma entrada."""
    from idioma_jc import tr
    t = normal(texto).strip(' ?!¿.')
    prefijo = re.match(r'(?:(?:en|in) )?(?:swu|star wars:? unlimited)[,: ]+', t)
    if prefijo:
        t = t[prefijo.end():].lstrip(' ¿')
    elif not hilo_swu:
        return None
    match = re.fullmatch(
        r'([a-z]+) (?:y|and) ([a-z]+) (?:son dos nombres para|are two names for) ([a-z]+)'
        r'|(?:is )?([a-z]+) (?:es lo mismo que|the same as|equivale a|=) ([a-z]+)', t)
    if not match:
        return None
    palabras = {p for p in match.groups() if p}
    entradas = {catalogo().get(ALIAS.get(p, p)) for p in palabras}
    if len(palabras) < 2 or None in entradas or len(entradas) != 1:
        return None
    c = entradas.pop()
    alias = ', '.join(sorted(p.capitalize() for p in palabras if p in ALIAS))
    nota = tr(f' Alias no oficiales en SWU: {alias}.', f' Unofficial SWU aliases: {alias}.') if alias else ''
    return tr(f'**Una sola habilidad: {c.es} en español y {c.en} en inglés.**',
              f'**One ability: {c.en} in English and {c.es} in Spanish.**') + nota + f' (SWU § {c.regla})'
