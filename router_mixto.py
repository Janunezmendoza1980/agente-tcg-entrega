"""Reglas conservadoras para resolver mensajes completos sin llamar al modelo."""

import re
import unicodedata
from codigos_swu import PATRON, separar_referencia


def normalizar(texto):
    texto = unicodedata.normalize('NFKD', texto.casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9_]+', ' ', texto)).strip()


ALIAS = {
    'magic_the_gathering': ('magic', 'magic the gathering', 'mtg'),
    'disney_lorcana': ('lorcana', 'disney lorcana'),
    'flesh_and_blood': ('flesh and blood',),
    'one_piece_card_game': ('one piece', 'one piece card game'),
    'star_wars_unlimited': ('star wars unlimited', 'swu'),
    'cyberpunk_tcg': ('cyberpunk', 'cyberpunk tcg'),
    'digimon_card_game': ('digimon', 'digimon card game'),
    'pokemon_tcg': ('pokemon', 'pokemon tcg'),
}


def _juego(texto, juegos):
    coincidencias = [j for j in juegos if texto in ALIAS.get(j, ()) or texto == j]
    return coincidencias[0] if len(coincidencias) == 1 else None


def pide_estrategia(texto):
    return bool(re.search(
        r'\b(?:mejor (?:jugada|estrategia|secuencia de ataques)|(?:me )?conviene (?:atacar|jugar|usar)|'
        r'(?:ganar|terminar la partida) (?:en )?este turno|que (?:carta |unidad )?'
        r'(?:deberia|debo) (?:jugar|atacar|usar)|(?:recomienda|sugiere)me una jugada|'
        r'best (?:play|move)|win this turn)\b', normalizar(texto)))


_SWU = 'star_wars_unlimited'
_FICHA = re.compile(
    r'(?:qué hace|que hace|muéstrame|muestrame|enséñame|ensename|dame el texto de|'
    r'cuánto cuesta|cuanto cuesta|qué aspectos tiene|que aspectos tiene|'
    r'cuántos puntos de vida tiene|cuantos puntos de vida tiene) (?:la carta )?(.{2,120})',re.I)
_CODIGO = re.compile(r'(?<!\w)'+PATRON.pattern+r'(?!\w)',re.I)


def _swu(consulta):
    """Solo expresiones completas. Una carta nombrada nunca pierde su título."""
    limpia = consulta.strip(' ¿?!.')
    prefijo = re.match(r'^(?:en )?(?:swu|star wars unlimited)\b[.,: ]*', limpia, re.I)
    if prefijo:
        limpia = limpia[prefijo.end():].lstrip(' ¿')
    if re.search(r'\b(?:web|busca|investiga|internet|recomienda|mejor|estrategia|combo)\b',
                 normalizar(limpia)) or pide_estrategia(limpia):
        return None
    ban = re.fullmatch(r'est[áa] (?:banead[ao]|prohibid[ao]) (.{2,80}?) en (Premier|Twin Suns|Eternal)', limpia, re.I)
    if prefijo and ban and not re.search(r'\b(?:y|o)\b|[?¿]',ban[1],re.I):
        return dict(ruta='banlist',juego=_SWU,carta=ban[1],formato=ban[2],origen='reglas')
    if re.search(r'\b(?:prohibid\w*|banead\w*|banlist|legal|permitid\w*|magic|lorcana|pokemon|digimon)\b',
                 normalizar(limpia)):
        return None
    ficha = _FICHA.fullmatch(limpia)
    if ficha and _CODIGO.search(ficha[1]):
        ref,nombre = separar_referencia(ficha[1], admitir_nuevos=True)
        if ref and not re.search(r'\b(?:si|al|cuando|con|contra|o|y|en|tras|puedo)\b|[?¿,]',nombre,re.I):
            return dict(ruta='reglas',juego=_SWU,cartas_swu=[ficha[1]],solo_ficha=True,origen='reglas')
    return None


def decidir_por_reglas(consulta, juegos):
    """Devuelve una decisión solo cuando el mensaje entero encaja sin ambigüedad."""
    # Las descripciones de adjuntos pueden contener frases que no son una petición.
    if '\n' in consulta or '[' in consulta or ']' in consulta:
        return None
    texto = normalizar(consulta)
    if texto in {'hola', 'buenas', 'buenos dias', 'buenas tardes', 'buenas noches',
                 'gracias', 'muchas gracias', 'adios'}:
        return {'ruta': 'directo', 'origen': 'reglas'}

    # Acceso explícito al inventario sin depender del modelo para desambiguar.
    ficha = re.fullmatch(r'\s*(?:/carta\s+swu|ficha\s+swu)\s*:?\s+(.{2,120})', consulta, re.I)
    if ficha and 'star_wars_unlimited' in juegos:
        return {'ruta': 'reglas', 'origen': 'reglas', 'juego': 'star_wars_unlimited',
                'cartas_swu': [ficha[1].strip()], 'solo_ficha': True}

    if _SWU in juegos:
        local = _swu(consulta)
        if local:
            return local

    lista = re.fullmatch(
        r'(?:lista de cartas (?:baneadas|prohibidas)|que cartas (?:estan )?(?:baneadas|prohibidas))'
        r' (?:de|en|para) (.+)', texto)
    if lista:
        juego = _juego(lista.group(1), juegos)
        if juego:
            return {'ruta': 'banlist', 'juego': juego, 'carta': None,
                    'formato': None, 'origen': 'reglas'}

    regla = re.fullmatch(r'(?:como se gana|como se gana una partida|como gano) (?:en|a) (.+)', texto)
    if regla:
        juego = _juego(regla.group(1), juegos)
        if juego:
            return {'ruta': 'reglas', 'juego': juego, 'origen': 'reglas'}
    return None


def validar_decision_modelo(decision, juegos):
    """Descarta formas o argumentos inseguros y evita inventar una ruta."""
    if not isinstance(decision, dict) or decision.get('ruta') not in {'directo', 'reglas', 'banlist', 'investigar', 'eventos_swu'}:
        return {'ruta': 'aclarar', 'origen': 'error_modelo'}
    resultado = {'ruta': decision['ruta'], 'origen': 'modelo'}
    if decision.get('estrategia') is True:
        return {'ruta':'alcance', 'origen':'modelo'}
    juego = decision.get('juego')
    if juego is not None and (not isinstance(juego, str) or juego not in juegos):
        return {'ruta': 'aclarar', 'origen': 'error_modelo'}
    resultado['juego'] = juego
    if resultado['ruta'] == 'eventos_swu' and juego not in (_SWU, None):
        return {'ruta':'aclarar','origen':'error_modelo'}
    for campo in ('carta', 'formato'):
        valor = decision.get(campo)
        if valor is not None and (not isinstance(valor, str) or not 2 <= len(valor.strip()) <= 80):
            return {'ruta': 'aclarar', 'origen': 'error_modelo'}
        resultado[campo] = valor.strip() if valor is not None else None
    if resultado['ruta'] == 'reglas' and juego in ('star_wars_unlimited', None):
        refs = decision.get('cartas_swu') or []
        if not isinstance(refs, list) or len(refs) > 12 or any(
                not isinstance(r, str) or not r.isprintable() or not 2 <= len(r.strip()) <= 120
                for r in refs):
            return {'ruta': 'aclarar', 'origen': 'error_modelo'}
        resultado['cartas_swu'] = [r.strip() for r in refs]
        resultado['solo_ficha'] = decision.get('solo_ficha') is True
        indices = decision.get('indices_swu') or []
        if not isinstance(indices, list) or len(indices)>12 or any(
                type(i) is not int or not 1 <= i <= 12 for i in indices):
            return {'ruta':'aclarar','origen':'error_modelo'}
        resultado['indices_swu'] = list(dict.fromkeys(indices))
    return resultado
