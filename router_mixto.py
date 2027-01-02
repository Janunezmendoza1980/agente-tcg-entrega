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

# Vocabulario cerrado para preguntas de mecánica sin nombres de cartas.
_MECANICAS = set("""accion acciones arena arenas arrollar aspecto aspectos atacante atacar ataque baraja base
bases carta cartas centinela combate coste credito dano danos defensa defensor descarte
draft duelo efecto efectos emboscada escudo escudos eternal experiencia fase ficha fichas
formato fuerza habilidad habilidades incursion iniciativa lider lideres mano mazo mazos
mejora mejoras mulligan partida premier preparacion reagrupamiento reagrupar recuperacion
recurso recursos ronda sabotaje sellado suns teson turno turnos twin unidad unidades vida""".split())
_GENERICAS = _MECANICAS | set("""a abajo abre activa activar ademas adicional adicionales agotada agotado al algo alguien
aliada aliadas aliado aliados ambas ambos antes aparte arriba atacar aumenta bastan boca
cada cantidad cero cinco clave como con considera contadores contando contar contra
contraria contrario contrarios copia copias costes cual cuales cuando cuanta cuantas cuanto
cuantos cuatro cuenta cuentan cuesta curado curar curo dados danada danado danar de debe
deben debo decidir decido del derrotada derrotado desde despues dice diez diferente
diferentes directamente disponibles distintas distintos donde dos durante e efecto efectos
el elegir empatadas empate empezar empleado en enemiga enemigas enemigo enemigos entre es
especial esta estan estas este estos ficha fichas final forma fuente funciona gana general
hace hacer hasta hay identidad ignora ignorar indica inicial iniciales inicio juego jugador
jugar jugarse la las limite limites llevar llevo lo los mas maxima maximo mayor me menor
menos mi minima minimas minimo minimos mirar mis misma mismo mismos necesita necesitan ni
ningun ninguna ninguno no nombre normal normalmente nueva nueve numero o objetivo objetivos
ocho oculta oculto oponente origina otra otras otro otros pagar palabra para parte pasa paso
permiten pide pierde pila podemos podria pone poner pongo por posiciones preparada preparado
preparar primer primera primero prioridad propia propias propio propios protege publica
publico puede pueden puedo punto puntos que queda quedan quedar quien recibe recibido
reducir reduzco regla reglas representar requieren resolver restante resto rival robar robo
sale se segunda segundo seis si siempre siete sin sobres sola solo son star su subtitulo
sucede suficientes sufre sufrir suma sus swu tamano tambien tengo tercera tercero termina
texto tiene titulo todas todo todos tokens tomar trata tres tu tus ultima ultimo un una unas
unicamente unlimited unos usar utiliza utilizar va vacio vale valido valor veces ver vez
wars y ya""".split())


def mecanica_swu(consulta):
    if len(consulta)>300 or re.search(r'[\n\[\]"/«»]', consulta):
        return False
    texto = normalizar(consulta)
    if re.search(r'\b(?:ficha swu|que hace|texto de|nombre de la unidad|como (?:gano|se gana))\b', texto):
        return False
    if not re.search(r'\b(swu|star wars unlimited)\b', texto) or pide_estrategia(consulta):
        return False
    palabras = {p for p in texto.split() if not p.isdecimal()}
    if 'impresa' in palabras and 'fuerza' in palabras:
        from glosario_swu import detectar
        if any(re.search(r'\b(?:con|sin) ' + re.escape(nombre) + r'\b', texto)
               for nombre, _ in detectar(consulta)):
            palabras.discard('impresa')
    return bool(palabras & _MECANICAS) and palabras <= _GENERICAS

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
    if prefijo:
        legal = re.fullmatch(r'(?:es|est[áa]) (.{2,80}?) (?:legal|suspendid[ao]) en (Premier|Twin Suns|Eternal)', limpia, re.I)
        legal = legal or re.fullmatch(r'is (.{2,80}?) (?:legal|suspended|banned) in (Premier|Twin Suns|Eternal)', limpia, re.I)
        if legal:
            return dict(ruta='banlist', juego=_SWU, carta=legal[1], formato=legal[2], origen='reglas')
    ban = re.fullmatch(r'est[áa] (?:banead[ao]|prohibid[ao]|suspendid[ao]) (.{2,80}?) en (Premier|Twin Suns|Eternal)', limpia, re.I)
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
    ficha = re.fullmatch(r'\s*(?:/carta\s+swu|ficha\s+swu|/card\s+swu|swu\s+card)\s*:?\s+(.{2,120})', consulta, re.I)
    if ficha and 'star_wars_unlimited' in juegos:
        return {'ruta': 'reglas', 'origen': 'reglas', 'juego': 'star_wars_unlimited',
                'cartas_swu': [ficha[1].strip()], 'solo_ficha': True}

    if _SWU in juegos:
        lista_swu = re.fullmatch(
            r'(?:que cartas (?:estan )?suspendidas(?: hay)? en|(?:which|what) cards are suspended in) '
            r'(?:swu|star wars unlimited)(?: (?:en|in) (premier|eternal|twin suns))?', texto)
        if lista_swu:
            return dict(ruta='banlist', juego=_SWU, carta=None, formato=lista_swu[1], origen='reglas')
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
    if resultado['ruta'] in ('reglas', 'banlist') and juego in ('star_wars_unlimited', None):
        refs = decision.get('cartas_swu') or []
        if not isinstance(refs, list) or len(refs) > 12 or any(
                not isinstance(r, str) or not r.isprintable() or not 2 <= len(r.strip()) <= 120
                for r in refs):
            return {'ruta': 'aclarar', 'origen': 'error_modelo'}
        resultado['cartas_swu'] = [r.strip() for r in refs]
        resultado['solo_ficha'] = resultado['ruta'] == 'reglas' and decision.get('solo_ficha') is True
        indices = decision.get('indices_swu') or []
        if not isinstance(indices, list) or len(indices)>12 or any(
                type(i) is not int or not 1 <= i <= 12 for i in indices):
            return {'ruta':'aclarar','origen':'error_modelo'}
        resultado['indices_swu'] = list(dict.fromkeys(indices))
    return resultado
