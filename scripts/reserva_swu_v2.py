"""Ejecuta solo entradas congeladas. La clave y los resultados quedan fuera del proyecto."""
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import argparse
import hashlib
import json
import logging
from pathlib import Path
import sys

import os
ROOT = Path(os.environ.get('SWU_EVAL_ROOT', Path(__file__).resolve().parents[1])).resolve()
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

ENTRADAS = 'd1d371bb3756b9655b625385ad71d5de094fdbba1af8fc028ed99e3540e6bf04'
ENTRADAS_V3 = '3e815da0d6e7c6029651f53a5be7fd2645a63404d0e86f2556c368d6d1910212'
RESERVAS = {
    '3c3421fc661b52f13ed6f5a739eb9ea98b0c62abf99a613297fe3a01f49531be':
        ('SWU-reserva-v4', 40, 'ec0fe6dbfb211202ae56a566eaec77d8fb4a30d9569ad7fcff1e7ddb168467fd'),
    ENTRADAS: ('SWU-reserva-v2', 40, '4dc7950e5ba0ec1239e39951bff03b9c146fa750d7945f7165543e1dc9eb284f'),
    ENTRADAS_V3: ('SWU-reserva-v3', 24, '7bea41195352255371468e4eb900089da184afb6e41ef045aa4f2a5eb5168181'),
}


def caso(entrada, destino, meta):
    sys.path.insert(0, str(ROOT))
    logging.disable(logging.WARNING)
    from scripts.evaluar_swu import conversar, get_client
    cliente = get_client()
    ruta = destino / (entrada['id'] + '.json')
    with cliente.start_as_current_observation(name=RESERVAS[meta['entradas']][0], input=entrada, metadata=meta) as span:
        salida = conversar(entrada['turnos'])
        span.update(output=salida)
        registro = dict(id=entrada['id'], traza=span.trace_id, salida=salida)
        with ruta.open('x', encoding='utf8') as f:
            json.dump(registro, f, ensure_ascii=False)
    cliente.flush()
    return registro['id'], salida['segundos'], salida['turnos'][-1].get('error_tipo')


def main():
    from scripts.evaluar_swu import get_client, config, habilitada, ds
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('entradas', type=Path)
    cli.add_argument('destino', type=Path)
    cli.add_argument('--ejecutar', action='store_true', required=True)
    args = cli.parse_args()
    datos = args.entradas.read_bytes()
    huella = hashlib.sha256(datos).hexdigest()
    ds.exigir(huella in RESERVAS, 'Entrada alterada')
    _, cantidad, clave = RESERVAS[huella]
    entradas = list(map(json.loads, datos.splitlines()))
    destino = args.destino.resolve()
    ds.exigir(not destino.is_relative_to(ROOT), 'Usar una carpeta privada externa')
    ds.exigir(config.USAR_VERTEX and config.DATABASE_URL and habilitada()
              and get_client().auth_check(), 'Revisar servicios')
    meta = dict(inicio=datetime.now(timezone.utc).isoformat(), modelo=config.MODELO_GENERATIVO,
                embedding=config.MODELO_EMBEDDINGS, reglamento='9.0', cartas=2560,
                huella=clave, entradas=huella, procesos=3,
                codigo={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ROOT.glob('*.py')})
    destino.mkdir(parents=True, exist_ok=True)
    manifiesto = destino / 'config.json'
    if manifiesto.exists():
        anterior = json.loads(manifiesto.read_bytes())
        ds.exigir(dict(meta, inicio=anterior['inicio']) == anterior, 'Ha cambiado la configuración')
        meta = anterior
    else:
        manifiesto.write_text(json.dumps(meta, indent=2), encoding='utf8')
    with ProcessPoolExecutor(max_workers=3) as pool:
        trabajos = [pool.submit(caso, e, destino, meta) for e in entradas
                    if not (destino / (e['id'] + '.json')).exists()]
        for t in trabajos:
            print(*t.result(), flush=True)
    registros = [(destino / (e['id'] + '.json')).read_bytes() for e in entradas]
    ds.exigir(len({json.loads(r)['traza'] for r in registros}) == cantidad, 'Revisar las trazas')
    sello = hashlib.sha256(b'\n'.join(registros)).hexdigest()
    with (destino / 'cierre.sha256').open('x') as f:
        f.write(sello)
    print('Cierre', sello)


if __name__ == '__main__':
    main()
