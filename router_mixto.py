"""Reglas conservadoras para resolver mensajes completos sin llamar al modelo."""

import re
import unicodedata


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


def decidir_por_reglas(consulta, juegos):
    """Devuelve una decisión solo cuando el mensaje entero encaja sin ambigüedad."""
    # Las descripciones de adjuntos pueden contener frases que no son una petición.
    if '\n' in consulta or '[' in consulta or ']' in consulta:
        return None
    texto = normalizar(consulta)
    if texto in {'hola', 'buenas', 'buenos dias', 'buenas tardes', 'buenas noches',
                 'gracias', 'muchas gracias', 'adios'}:
        return {'ruta': 'directo', 'origen': 'reglas'}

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
    if not isinstance(decision, dict) or decision.get('ruta') not in {'directo', 'reglas', 'banlist', 'investigar'}:
        return {'ruta': 'aclarar', 'origen': 'error_modelo'}
    resultado = {'ruta': decision['ruta'], 'origen': 'modelo'}
    juego = decision.get('juego')
    if juego is not None and (not isinstance(juego, str) or juego not in juegos):
        return {'ruta': 'aclarar', 'origen': 'error_modelo'}
    resultado['juego'] = juego
    for campo in ('carta', 'formato'):
        valor = decision.get(campo)
        if valor is not None and (not isinstance(valor, str) or not 2 <= len(valor.strip()) <= 80):
            return {'ruta': 'aclarar', 'origen': 'error_modelo'}
        resultado[campo] = valor.strip() if valor is not None else None
    return resultado
