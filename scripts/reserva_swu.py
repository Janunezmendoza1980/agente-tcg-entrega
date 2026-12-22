"""Ejecuta solo entradas congeladas. La clave y los resultados quedan fuera del proyecto."""
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone
import argparse
import hashlib
import json
import logging
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

ENTRADAS = '6739ae7ab4cd3b013284a3da8c91ddeb761355120f0e75c1135d16a2da7ee2df'


def caso(entrada, destino, meta):
    sys.path.insert(0, str(ROOT))
    logging.disable(logging.WARNING)
    from scripts.evaluar_swu import conversar, get_client
    cliente = get_client()
    ruta = destino / (entrada['id'] + '.json')
    with cliente.start_as_current_observation(name='SWU-reserva-v1', input=entrada, metadata=meta) as span:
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
    ds.exigir(hashlib.sha256(datos).hexdigest() == ENTRADAS, 'Entrada alterada')
    entradas = list(map(json.loads, datos.splitlines()))
    destino = args.destino.resolve()
    ds.exigir(not destino.is_relative_to(ROOT), 'Usar una carpeta privada externa')
    ds.exigir(config.USAR_VERTEX and config.DATABASE_URL and habilitada()
              and get_client().auth_check(), 'Revisar servicios')
    meta = dict(inicio=datetime.now(timezone.utc).isoformat(), modelo=config.MODELO_GENERATIVO,
                embedding=config.MODELO_EMBEDDINGS, reglamento='9.0', cartas=2560,
                huella=ds.HUELLAS['R'], entradas=ENTRADAS, procesos=3,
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
    ds.exigir(len({json.loads(r)['traza'] for r in registros}) == 40, 'Revisar las trazas')
    sello = hashlib.sha256(b'\n'.join(registros)).hexdigest()
    with (destino / 'cierre.sha256').open('x') as f:
        f.write(sello)
    print('Cierre', sello)


if __name__ == '__main__':
    main()
