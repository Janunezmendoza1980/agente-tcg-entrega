"""Valida el conjunto SWU v1 y exporta entradas sin respuestas, sin usar la red."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata

ROOT = Path(__file__).resolve().parents[1]
ENSAYO = ROOT / 'docs' / 'casos-swu-ensayo-v1.json'
HUELLAS = {
    'D': '40238a39a81a49b57154a76ccb6e8d6cc63e9bddc7903babfeb0cc84ecbe54b3',
    'R': '6df513b89cbcd4e48f03254544b46d6833654a0df20a90c5250178bec617a6c1',
}
TAMANOS = {'D': 8, 'R': 40}
CATEGORIAS = {'reglas', 'interaccion', 'mesa', 'seguimiento', 'limite'}
ACCIONES = {'resolver', 'aclarar', 'abstenerse', 'redirigir'}


def huella(casos):
    canon = json.dumps(casos, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(canon.encode()).hexdigest()


def normalizar(s):
    texto = unicodedata.normalize('NFKD', s.casefold())
    return ' '.join(re.findall('[a-z0-9]+', texto))


def exigir(ok, motivo):
    if not ok:
        raise ValueError(motivo)


def validar(casos, grupo):
    exigir(isinstance(casos, list) and len(casos) == TAMANOS[grupo], 'Tamaño de grupo incorrecto')
    familias, preguntas = set(), set()
    for i, c in enumerate(casos, 1):
        ref = f'{grupo}{i:03}'
        exigir(set(c) == {'id','familia','categoria','turnos','esperado'} and c['id'] == ref,
               f'{ref} identificador o esquema incorrecto')
        exigir(c['categoria'] in CATEGORIAS and c['familia'] and c['familia'] not in familias,
               f'{ref} categoría o familia no válida')
        familias.add(c['familia'])
        turnos = c['turnos']
        exigir(isinstance(turnos, list) and turnos and
               (len(turnos) > 1) == (c['categoria'] == 'seguimiento'), f'{ref} secuencia incorrecta')
        for q in turnos:
            exigir(isinstance(q, str) and normalizar(q) and normalizar(q) not in preguntas,
                   f'{ref} turno vacío o repetido')
            preguntas.add(normalizar(q))
        e = c['esperado']
        exigir(e['accion'] in ACCIONES and
               (e['accion'] == 'resolver') == (c['categoria'] != 'limite'), f'{ref} acción inesperada')
        for k in ('conclusion','fundamento','error_critico'):
            exigir(isinstance(e[k], str) and e[k].strip(), f'{ref} falta {k}')
        exigir(isinstance(e['reglas'], list) and (e['reglas'] or e['accion'] in ('redirigir','abstenerse')),
               f'{ref} sin referencia')
        for r in e['reglas']:
            exigir(re.fullmatch(r'\d{1,2}(?:\.\d{1,2}){1,2}', r['apartado']) and
                   type(r['pagina']) is int and 4 <= r['pagina'] <= 56, f'{ref} referencia no válida')
        codigos = e['cartas']
        exigir(isinstance(codigos,list) and len(set(codigos)) == len(codigos) and
               all(re.fullmatch(r'[A-Z0-9]{3,4}-T?\d{3}', k) for k in codigos),
               f'{ref} código de carta incorrecto')
    exigir({c['categoria'] for c in casos} == CATEGORIAS, 'Cobertura incompleta')
    exigir(huella(casos) == HUELLAS[grupo], 'Ha cambiado la versión congelada. Revisa antes de evaluar.')


def referencias(casos):
    return {k for c in casos for k in c['esperado']['cartas']}


def comprobar_separacion(ensayo, reserva):
    def claves(casos):
        return {normalizar(t) for c in casos for t in c['turnos']}
    exigir(not claves(ensayo) & claves(reserva), 'Turnos compartidos')
    exigir(not {x['familia'] for x in ensayo} & {x['familia'] for x in reserva}, 'Familias compartidas')
    exigir(not referencias(ensayo) & referencias(reserva), 'Cartas compartidas')


def comprobar_anteriores(casos):
    previas = set()
    for f in sorted((ROOT / 'docs').glob('casos-*.json')):
        if f.name.startswith('casos-swu-'):
            continue
        for c in json.loads(f.read_bytes()):
            if isinstance(c, dict) and c.get('pregunta'):
                previas.add(normalizar(c['pregunta']))
    exigir(not any(normalizar(q) in previas for c in casos for q in c['turnos']),
           'Hay coincidencias con las preguntas de evaluación anteriores')


def entradas(casos):
    # La unidad de evaluación es una conversación. Al grafo solo se le pasa un turno cada vez.
    return [{'id': c['id'], 'turnos': list(c['turnos'])} for c in casos]


def cargar(reserva=None):
    ensayo = json.loads(ENSAYO.read_bytes())
    validar(ensayo, 'D')
    comprobar_anteriores(ensayo)
    if reserva is None:
        return ensayo
    casos = json.loads(reserva.read_bytes())
    validar(casos, 'R')
    comprobar_separacion(ensayo, casos)
    comprobar_anteriores(casos)
    return casos


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--reserva', type=Path, help='Fichero reservado externo. Por defecto usa el ensayo.')
    parser.add_argument('--entradas', type=Path, help='Crear un JSONL nuevo con los turnos sin soluciones.')
    args = parser.parse_args()
    casos = cargar(args.reserva)
    if args.entradas:
        destino = args.entradas.resolve()
        if args.reserva and destino.is_relative_to(ROOT):
            parser.error('Guarda la reserva fuera del proyecto.')
        with destino.open('x', encoding='utf-8', newline='\n') as f:
            for c in entradas(casos):
                f.write(json.dumps(c, ensure_ascii=False) + '\n')
    print(json.dumps(dict(casos=len(casos), turnos=sum(len(c['turnos']) for c in casos),
                          cartas=len(referencias(casos)), categorias=Counter(c['categoria'] for c in casos),
                          sha256=huella(casos)), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
