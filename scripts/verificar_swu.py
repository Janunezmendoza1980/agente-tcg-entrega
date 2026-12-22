"""Concilia un ensayo ya ejecutado con Langfuse sin llamar de nuevo al agente."""
import argparse
from collections import Counter
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import sys
from uuid import NAMESPACE_URL, uuid5

if __name__ == '__main__':
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import config  # carga la configuración del proyecto
from langfuse import get_client
from scripts import dataset_swu as ds
from scripts.evaluar_swu import DATASET, indicadores

REVISION = 'swu_completo_revision_ia'


def parse(valor):
    return json.loads(valor) if isinstance(valor, str) else valor


def uso(cliente, traza, inicio, salida):
    llamadas = [c for t in salida['turnos'] for c in t['llamadas']]
    eventos = []
    cursor = None
    while True:
        obs = cliente.api.observations.get_many(trace_id=traza, from_start_time=inicio,
                                                fields='core,basic,usage,model', limit=100, cursor=cursor)
        eventos.extend(o for o in obs.data if o.type in ('GENERATION','EMBEDDING'))
        cursor = obs.meta.cursor
        if not cursor:
            break
    validos = [o for o in eventos if o.level != 'ERROR']
    locales = Counter((c['paso'], c['modelo'], c['entrada'], c['salida']) for c in llamadas)
    remotos = Counter((o.name, o.model, (o.usage_details or {}).get('input'),
                       (o.usage_details or {}).get('output', 0)) for o in validos)
    ds.exigir(locales == remotos, 'Difieren las llamadas de Langfuse y las locales en ' + traza)
    modelos = {}
    for o in validos:
        m = modelos.setdefault(o.model, dict(llamadas=0, entrada=0, salida=0,
                                             sin_precio=0, usd_langfuse=None))
        m['llamadas'] += 1
        for campo, clave in [('entrada','input'), ('salida','output')]:
            m[campo] += (o.usage_details or {}).get(clave, 0)
        if o.total_cost is None:
            m['sin_precio'] += 1
        else:
            m['usd_langfuse'] = round((m['usd_langfuse'] or 0) + o.total_cost, 10)
    return dict(modelos=modelos, intentos_fallidos=len(eventos)-len(validos),
                razonamiento=sum(c.get('razonamiento') or 0 for c in llamadas))


def verificar(cliente, ruta):
    info = json.loads(ruta.read_bytes())
    ds.exigir(info['dataset'] == DATASET and info['configuracion']['sha256'] == ds.HUELLAS['D'],
              'El informe no corresponde al ensayo v1')
    inicio = datetime.strptime(info['nombre'], 'swu-%Y%m%dT%H%M%SZ').replace(tzinfo=timezone.utc)
    inicio -= timedelta(minutes=5)
    remotos = cliente.api.experiments.list_items(from_start_time=inicio,
        experiment_id=info['experimento'], fields='core,dataset,io,scores', limit=100)
    locales = list(map(json.loads, ruta.with_suffix('.jsonl').read_text(encoding='utf-8').splitlines()))
    salidas = {x['id']:x['salida'] for x in locales}
    casos = {x['id']:x for x in ds.cargar()}
    ds.exigir(len(locales) == len(remotos.data) == len(casos) and salidas.keys() == casos.keys(),
              'Faltan resultados o se han duplicado')
    filas = {}
    for r in remotos.data:
        entrada = parse(r.input)
        k = entrada['id']
        ds.exigir(k in casos and k not in filas and r.experiment_dataset_id == info['dataset_id']
                  and info['trazas'][k] == r.trace_id, 'Revisar el vínculo de la traza')
        clave = casos[k]['esperado']
        salida = salidas[k]
        ds.exigir(entrada == ds.entradas([casos[k]])[0] and parse(r.expected_output) == clave
                  and parse(r.output) == salida, 'No coincide el contenido de ' + k)
        scores = {s.name:s.value for s in r.scores or []}
        for e in indicadores(output=salida, expected_output=clave):
            ds.exigir(scores.get(e.name) == e.value, 'Falta puntuación ' + e.name + ' en ' + k)
        filas[k] = dict(traza=r.trace_id, observacion=r.id, medidas=scores,
                        consumo=uso(cliente, r.trace_id, inicio, salida))
    return dict(experimento=info['experimento'], url=info['url'], casos=filas)


def publicar_revision(cliente, informe, revision):
    filas = informe['casos']
    ds.exigir(informe['experimento'] == revision['experimento'] and
              filas.keys() == revision['casos'].keys(), 'La revisión pertenece a otra ejecución')
    pendientes = []
    for k, (estado, texto) in revision['casos'].items():
        ds.exigir(estado in ('completo','parcial','incorrecto','error_tecnico') and texto.strip(),
                  'Revisión inválida en ' + k)
        fila = filas[k]
        valor = int(estado == 'completo')
        if REVISION in fila['medidas']:
            ds.exigir(fila['medidas'][REVISION] == valor, 'Ya existe otra puntuación en ' + k)
            continue
        pendientes.append(dict(name=REVISION, value=valor, trace_id=fila['traza'],
            observation_id=fila['observacion'], data_type='NUMERIC',
            score_id=str(uuid5(NAMESPACE_URL, REVISION + '/' + fila['traza'])),
            comment=f'Revisión de IA según rúbrica v1 · {estado}. {texto}',
            metadata={'resultado':estado, 'origen':'revision_ia'}))
    for datos in pendientes:
        cliente.create_score(**datos)
    cliente.flush()
    return len(pendientes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('informe', type=Path)
    parser.add_argument('--publicar-revision', type=Path, help='Revisión del ensayo vinculada al ID del experimento')
    args = parser.parse_args()
    cliente = get_client()
    informe = verificar(cliente, args.informe)
    if args.publicar_revision:
        n = publicar_revision(cliente, informe, json.loads(args.publicar_revision.read_bytes()))
        print('Revisiones enviadas:', n, file=sys.stderr)
    print(json.dumps(informe, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
