"""Referencias estándar. Las reimpresiones comparten una sola ficha en Neon."""
import json
from pathlib import Path
import re

COLECCIONES = ('SOR','SHD','JTL','TWI','LOF','IBH','SEC','G25','P25','LAW','TS26','ASH','HMW','IC27')
PATRON = re.compile(r'(' + '|'.join(COLECCIONES) + r')[ _#–—-]*(T?)([0-9]{1,3})(?:/\d+)?')
REIMPRESIONES = json.loads((Path(__file__).parent / 'datos' / 'reimpresiones_swu.json').read_bytes())
_EN_TITULO = re.compile(r'(?<!\w)' + PATRON.pattern + r'(?!\w)', re.IGNORECASE)
_NUEVO = re.compile(r'(?<!\w)([A-Z]{2,3}\d{0,2})[-_](T?\d{3})(?!\w)', re.IGNORECASE)
# Designaciones impresas en títulos y subtítulos de la colección. Se cotejan
# igualmente con el nombre de la ficha y nunca cuentan como referencia de set.
MODELOS_IMPRESOS = frozenset({'ARC-170', 'HWK-290', 'ST-149'})


def codigo(valor):
    m = PATRON.fullmatch(valor.strip().upper())
    if not m:
        return ''
    ref = f'{m[1]}-{m[2]}{m[3].zfill(3)}'
    return REIMPRESIONES.get(ref, ref)


def separar_referencia(texto, *, admitir_nuevos=False):
    """Un único código al principio o al final, con título opcional."""
    hallados = list(_EN_TITULO.finditer(texto))
    if admitir_nuevos:
        hallados.extend(m for m in _NUEVO.finditer(texto)
                        if m[1].upper() not in COLECCIONES and m[0].upper() not in MODELOS_IMPRESOS)
    if len(hallados) != 1:
        return '', texto
    m = hallados[0]
    separadores = ' ()[]{}:·,–—-'
    antes = texto[:m.start()].strip(separadores)
    despues = texto[m.end():].strip(separadores)
    if antes and despues:
        return '', texto
    return codigo(m[0]) or m[0].upper().replace('_', '-'), antes or despues
