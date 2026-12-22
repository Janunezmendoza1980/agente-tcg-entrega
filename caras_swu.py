"""Proyección por cara. Conserva los iconos repetidos y la incertidumbre."""
from collections import Counter
import json
from pathlib import Path
import re
import unicodedata

LIDERES = json.loads((Path(__file__).parent / 'datos' / 'caras_swu.json').read_bytes())
ASPECTOS = {'Villainy': 'Maldad', 'Heroism': 'Heroísmo', 'Command': 'Mando',
            'Aggression': 'Agresividad', 'Vigilance': 'Vigilancia', 'Cunning': 'Astucia'}


def clave(s):
    return re.sub('[^a-z0-9]', '', unicodedata.normalize('NFKD', s or '').casefold())


def proyectar(ficha):
    codigo = ficha.get('codigo_ref')
    lider = ficha.get('tipo') == 'Leader'
    zonas = ficha.get('textos', {})
    doble = lider or ficha.get('doble_cara')
    iconos = {'anverso': list(Counter(ficha['aspectos']).elements())}
    if lider:
        iconos = LIDERES.get(codigo, {})
    if codigo == 'TWI-017':
        # El título de la traducción agrupa ambas caras y el texto ES venía invertido.
        ficha['nombre'] = 'Canciller Palpatine' if ficha['idioma'] == 'es' else 'Chancellor Palpatine'
        ficha['titulos'].update(es=['Canciller Palpatine', 'Juega a dos bandas'],
                                dorso_es=['Darth Sidious', 'Juega a dos bandas'],
                                dorso_en=['Darth Sidious', 'Playing Both Sides'])
        if 'empieza la partida' in zonas.get('reverso', {}).get('texto', '').lower() and 'anverso' in zonas:
            zonas['anverso'], zonas['reverso'] = zonas['reverso'], zonas['anverso']
    caras = {}
    for lado in (('anverso', 'reverso') if doble else ('anverso',)):
        dorso = lado == 'reverso'
        datos = dict(nombre=ficha['nombre'], aspectos=iconos.get(lado),
                     tipo=(ficha.get('tipo_secundario') if dorso else ficha.get('tipo')),
                     rasgos=ficha.get('rasgos', []))
        if codigo == 'TWI-017' and dorso:
            datos.update(nombre='Darth Sidious', rasgos=['Force', 'Separatist', 'Sith'])
        if lado in zonas:
            datos['zona_texto'] = lado
        if datos['tipo'] in ('Unit', 'Leader Unit', 'Base', 'Token Unit'):
            datos.update({k:ficha[k] for k in ('fuerza','vida') if k in ficha})
        caras[lado] = datos
    ficha['caras'] = caras
    # Compatibilidad con los clientes que solo leen el anverso.
    ficha['aspectos'] = dict(Counter(iconos.get('anverso') or []))
    return ficha


def coincide(c, ficha, tipos):
    """Solo evidencia legible de una misma cara. Un rasgo leído como subtítulo no es un título."""
    nombre, sub = clave(c.get('nombre')), clave(c.get('subtitulo'))
    titulos = ficha.get('titulos', {})
    lados = ficha.get('caras') or {'anverso': ficha}
    equivalencias = {clave(x): k for k,v in ASPECTOS.items() for x in (k,v)}
    for lado, cara in lados.items():
        if c.get('cara') in ('anverso','reverso') and lado != c['cara']:
            continue
        if ficha.get('codigo_ref') == 'TWI-017' and nombre:
            if (nombre == 'darthsidious') != (lado == 'reverso'):
                continue
        rasgos = {clave(r) for r in cara.get('rasgos', [])}
        if titulos and nombre and not any(
                nombre == clave(n) and (not sub or sub == clave(s) or (not s and sub in rasgos))
                for n,s in titulos.values()):
            continue
        tipo = clave(c.get('tipo'))
        if tipo in ('leaderunit','unidadlider','liderunidad') and cara.get('tipo') != 'Leader Unit':
            continue
        if tipo in {clave(t) for t in (*tipos, *tipos.values())} and tipo not in {
                clave(x) for t in [cara.get('tipo'),ficha.get('tipo')] for x in [t,tipos.get(t)]}:
            continue
        if any(c.get(k) is not None and ficha.get(k) != c[k] for k in ('coste','fuerza','vida')):
            continue
        if c.get('aspectos') is not None and cara.get('aspectos') is not None:
            vistos = Counter(equivalencias.get(clave(v), '?') for v in c['aspectos'])
            if vistos != Counter(cara['aspectos']):
                continue
        if c.get('rasgos') and not {clave(r) for r in c['rasgos']} <= rasgos:
            continue
        return True
    return False
