"""Instantánea de la página de FFG. No extrapolar a otra temporada."""
from colecciones_swu import coleccion, normal
from codigos_swu import REIMPRESIONES, codigo
import cartas_swu_db

URL = 'https://www.starwarsunlimited.com/set-rotation-and-card-legality'
FECHA = '2026-12-31'
PREMIER = 'JTL LOF IBH SEC LAW ASH HMW IC27'.split()
SETS = {'Premier': PREMIER, 'Eternal': 'SOR SHD TWI LAW TS26 JTL LOF IBH SEC ASH HMW IC27'.split()}
SUSP = {'Premier': {'SEC-179':'Aggressive Negotiations','ASH-011':'Cad Bane',
                    'ASH-052':'Chimaera','ASH-079':'Koska Reeves','ASH-248':'Neel'},
        'Eternal': {'JTL-024':'Data Vault'}}


def evaluar(ref, formato, conjunto=False):
    if conjunto:
        series = {ref}
    else:
        ref = codigo(ref)
        if not ref:
            return 'sin confirmar'
        if ref in SUSP[formato]:
            return 'suspendida'
        series = {c.split('-')[0] for c in [ref]+[k for k,v in REIMPRESIONES.items() if v == ref]}
    if series.intersection(SETS[formato]):
        return 'legal' if conjunto else 'legal por colección o reimpresión'
    if series <= {'SOR','SHD','TWI'}:
        return 'fuera por rotación'
    if series <= set(SETS['Eternal']):
        return 'fuera del formato'
    return 'sin confirmar'


def consultar(carta, formato):
    formatos = [f for f in SETS if not formato or normal(formato.strip()) == normal(f)]
    def salida(texto):
        return dict(juego='star_wars_unlimited', carta=carta, formato_solicitado=formato,
                    dictamen_swu=f'{texto}\n\n[FFG · {FECHA}]({URL}). Otras fechas requieren confirmación.')
    if not formatos:
        return salida('Solo hay datos de legalidad para Premier y Eternal.')
    if not carta:
        return salida('\n\n'.join(f"{f} · Colecciones legales: {', '.join(SETS[f])}. Suspendidas: " +
            ', '.join(f'{v} ({k})' for k,v in SUSP[f].items()) + '.' for f in formatos))
    try:
        ref = coleccion(carta)
        conjunto = True
    except ValueError:
        conjunto = False
        try:
            r = cartas_swu_db.buscar(carta, limite=12)
        except ValueError:
            return salida('Indica el código de la carta o colección.')
        if r['estado'] != 'identificada':
            opciones = ', '.join(x['codigo_ref'] for x in r['candidatas'])
            return salida('Legalidad sin confirmar. Indica el código exacto de la carta. ' + opciones)
        ref = r['candidatas'][0]['codigo_ref']
    return salida('\n\n'.join(f'{ref} · {f}: {evaluar(ref, f, conjunto)}.' for f in formatos)
                  + (' Las suspensiones y reimpresiones se comprueban por carta.' if conjunto else ''))


def english(result):
    if 'dictamen_swu' in result:
        text = result['dictamen_swu']
        for original, translated in (
            ('Otras fechas requieren confirmación.', 'Other dates require confirmation.'),
            ('Solo hay datos de legalidad para Premier y Eternal.', 'Only Premier and Eternal are covered.'),
            ('Las suspensiones y reimpresiones se comprueban por carta.', 'Suspensions and reprints are checked per card.'),
            ('Indica el código de la carta o colección.', 'Provide a card or set code.'),
            ('Legalidad sin confirmar. Indica el código exacto de la carta.', 'Unconfirmed legality. Specify the exact card code.'),
            ('Colecciones legales', 'Legal sets'), ('Suspendidas', 'Suspended cards'),
            ('suspendida','suspended'), ('sin confirmar','unconfirmed'),
            ('legal por colección o reimpresión','legal by set or reprint'),
            ('fuera por rotación','rotated out'), ('fuera del formato','outside the format')):
            text = text.replace(original, translated)
        return text
    if result.get('ambigua'):
        return 'Specify the card code: ' + ', '.join(result['candidatas'])
    rows = result.get('lista', [result])
    lines = []
    fmt = result.get('formato_solicitado')
    for card in rows:
        for record in card.get('restricciones', []):
            if fmt and normal(fmt) != normal(record['formato']):
                continue
            status = {'prohibida':'banned', 'baneada':'banned', 'limitada':'limited',
                      'suspendida':'suspended', 'restringida':'restricted'}.get(record['estado'].lower(),record['estado'])
            lines.append(f"{card['carta']} · {record['formato']} · {status} · {record['fuente']} ({record['consultado']})")
    return '\n\n'.join(lines + ['Partial coverage. Check the official source to confirm legality.'])
