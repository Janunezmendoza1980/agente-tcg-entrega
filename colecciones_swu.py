"""Colecciones del inventario y filtros por referencia individual."""
import re
from unicodedata import normalize, combining

# Nombre en inglés, español y variantes de búsqueda.
SETS = {
    'SOR': ('Spark of Rebellion', 'La chispa de la rebelión', 'Chispa de la rebelión'),
    'SHD': ('Shadows of the Galaxy', 'Sombras de la galaxia'),
    'TWI': ('Twilight of the Republic', 'El ocaso de la República'),
    'JTL': ('Jump to Lightspeed', 'Salto a la velocidad de la luz'),
    'LOF': ('Legends of the Force', 'Leyendas de la Fuerza'),
    'IBH': ('Intro Battle: Hoth', 'Primera batalla: Hoth', 'Intro Battle Hoth'),
    'SEC': ('Secrets of Power', 'Secretos del poder'),
    'LAW': ('A Lawless Time', 'Una época sin ley'),
    'ASH': ('Ashes of the Empire', 'Cenizas del Imperio'),
    'HMW': ('Homeworlds', 'Mundos de origen', 'Home worlds'),
    'G25': ('2025 Gift Box', 'Gift Box 2025'),
    'P25': ('2025 Promo', 'Promo 2025'),
    'TS26': ('2026 Twin Suns', 'Twin Suns 2026'),
    'IC27': ('Icons 2027 Edition', 'Icons 2027'),
}


def normal(texto):
    return ''.join(c for c in normalize('NFD', texto.lower()) if not combining(c))


ALIAS = {normal(alias): k for k, nombres in SETS.items() for alias in (k, *nombres)}
PATRON = re.compile(r'(?<!\w)(?:' + '|'.join(map(re.escape, sorted(ALIAS, key=len, reverse=True)))
                    + r')(?!\w|[-_ ]*#?t?\d)')


def coleccion(valor):
    if not isinstance(valor, str) or normal(valor.strip()) not in ALIAS:
        raise ValueError('Colección SWU desconocida.')
    return ALIAS[normal(valor.strip())]


def filtros(texto):
    encontrados = list(PATRON.finditer(normal(texto)))
    if len(encontrados) != 1:
        return texto, None, None
    m = encontrados[0]
    antes, despues = texto[:m.start()].strip(' ()[]:-,'), texto[m.end():].strip(' ()[]:-,')
    if antes and despues or not (antes or despues):
        return texto, None, None
    # LAW y ASH también son palabras inglesas. No cortar nombres como «Law ...».
    if m.group() in ('law', 'ash') and not texto[m.start():m.end()].isupper() and not re.search(
            r'\b(de|from|set|colección)\s*$', antes, re.I):
        return texto, None, None
    nombre = re.sub(r'\s+(?:(?:de|del|from|in)(?: la| the)?\s+)?(?:set|colección)$|'
                    r'\s+(?:de|del|from|in)$', '', antes or despues, flags=re.I)
    nombre = re.sub(r'^(el|la|the)\s+', '', nombre, flags=re.I)
    tipo = re.match(r'^(líder|lider|leader|unidad|unit|evento|event|mejora|upgrade|base)\s+(.+)$', nombre, re.I)
    return (tipo[2] if tipo else nombre), ALIAS[m.group()], (tipo[1] if tipo else None)


def recuperar_filtro(referencia, pregunta):
    """Recupera el sufijo omitido por el router solo si está junto al nombre."""
    if filtros(referencia)[1] or not referencia:
        return referencia
    for m in PATRON.finditer(normal(pregunta)):
        previo = pregunta[:m.start()].rstrip(' (:-')
        previo = re.sub(r'\s+(?:de|del|from|in)(?: la| the)?(?: set| colección)?$', '', previo, flags=re.I)
        tipo = re.search(r'\b(?:(líder|lider|leader|unidad|unit) )?(?:darth )?' +
                         re.escape(normal(referencia).removeprefix('darth ')) + '$', normal(previo))
        if tipo:
            prefijo = (tipo[1] + ' ') if tipo[1] else ''
            return f'{prefijo}{referencia} ({ALIAS[m.group()]})'
    return referencia
