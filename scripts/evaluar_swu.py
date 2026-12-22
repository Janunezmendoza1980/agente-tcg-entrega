"""Ensayo SWU v1 en Langfuse. Solo --ejecutar llama a Vertex."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import re
import sys
import time
from uuid import NAMESPACE_URL, uuid4, uuid5

ROOT = Path(__file__).resolve().parents[1]
if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))

import config
import consumo
from langfuse import Evaluation, get_client
from langfuse.api.core.api_error import ApiError
from langgraph.checkpoint.memory import InMemorySaver
from grafo import construir_grafo
from observabilidad import habilitada, invocar
from scripts import dataset_swu as ds
from servicios import servicios_reales

DATASET = 'swu-ensayo-v1'
REGLAMENTO = 'SWH_Comp_Rules_v9_0'
DESCRIPCION = 'SWU · 8 conversaciones de ensayo. Las señales automáticas se revisan con la rúbrica v1.'


def sincronizar(client):
    casos = ds.cargar()
    esperados = {str(uuid5(NAMESPACE_URL, DATASET + '/' + c['id'])):
                 (entrada, c['esperado'], c['categoria'])
                 for c, entrada in zip(casos, ds.entradas(casos), strict=True)}
    try:
        dataset = client.get_dataset(DATASET)
    except ApiError as exc:
        if exc.status_code != 404:
            raise
        client.create_dataset(name=DATASET, description=DESCRIPCION)
        dataset = client.get_dataset(DATASET)

    def comparar(datos):
        vistos = set()
        for item in datos.items:
            ds.exigir(item.id in esperados and item.id not in vistos, 'Elemento ajeno o repetido en Langfuse')
            entrada, clave, _ = esperados[item.id]
            ds.exigir(item.input == entrada and item.expected_output == clave,
                      'Diferencia entre la copia local y Langfuse. No se sobrescriben casos.')
            vistos.add(item.id)
        return vistos

    vistos = comparar(dataset)
    for uid, (entrada, clave, categoria) in esperados.items():
        if uid not in vistos:
            client.create_dataset_item(id=uid, dataset_name=DATASET, input=entrada, expected_output=clave,
                                       metadata={'categoria': categoria, 'sha256': ds.HUELLAS['D']})
    dataset = client.get_dataset(DATASET)
    ds.exigir(comparar(dataset) == set(esperados), 'Sincronización incompleta')
    return dataset


def extraer(r):
    interrupciones = r.get('__interrupt__') or []
    peticion = interrupciones[0].value if interrupciones else {}
    if not isinstance(peticion, dict):
        peticion = {'tipo': 'otra', 'mensaje': str(peticion)}
    return dict(ruta=r.get('ruta'), origen=r.get('origen_router'), juego=r.get('juego_actual'),
                validacion=r.get('validacion_respuesta'), fuentes=r.get('fuentes') or [],
                respuesta=peticion.get('mensaje') or r.get('respuesta') or '',
                interrupcion=peticion.get('tipo') or ('otra' if interrupciones else None),
                opciones=[{'codigo': o['codigo'], 'etiqueta': o.get('etiqueta')}
                          for o in peticion.get('opciones', [])],
                cartas=[c['codigo_ref'] for c in r.get('fichas_swu') or []])


def conversar(turnos):
    # Ejecución secuencial en proceso propio. El registro de consumo es global.
    cfg = {'configurable': {'thread_id': 'ensayo-swu-' + uuid4().hex}}
    salidas = []
    grafo = None
    for i, texto in enumerate(turnos, 1):
        consumo.registro.nuevo_turno()
        inicio = time.monotonic()
        try:
            if grafo is None:
                grafo = construir_grafo(servicios_reales(), InMemorySaver())
            resultado = invocar(grafo, {'pregunta': texto, 'rutas_imagenes': [],
                                        'ruta_audio': None, 'quiere_voz': False}, cfg)
            paso = extraer(resultado)
        except Exception as exc:
            paso = {'error_tipo': type(exc).__name__}
        llamadas = [asdict(x) for x in consumo.registro.llamadas if not x.repetida]
        paso.update(turno=i, segundos=round(time.monotonic()-inicio, 3), llamadas=llamadas)
        salidas.append(paso)
        if paso.get('interrupcion') or paso.get('error_tipo'):
            break
    return {'turnos': salidas, 'turnos_previstos': len(turnos),
            'segundos': round(sum(t['segundos'] for t in salidas), 3)}


def paginas(fuentes):
    for f in fuentes:
        if f.get('documento') != REGLAMENTO:
            continue
        m = re.fullmatch(r'(\d+)(?:[-–](\d+))?', str(f.get('paginas')))
        if m:
            yield int(m[1]), int(m[2] or m[1])


def indicadores(*, output, expected_output, **kwargs):
    turnos = (output or {}).get('turnos') or []
    fin = turnos[-1] if turnos else {}
    def metrica(nombre, ok, texto):
        return Evaluation(name=nombre, value=int(bool(ok)), comment=texto)
    completo = (len(turnos) == output.get('turnos_previstos') and
                all(t.get('respuesta') and not t.get('error_tipo') for t in turnos))
    medidas = [metrica('swu_salida', completo, 'Hay respuesta o solicitud de aclaración en cada turno.'),
               Evaluation(name='swu_segundos', value=output['segundos'], comment='Conversación completa.')]
    codigos = set(expected_output['cartas'])
    if expected_output['accion'] == 'resolver':
        rangos = list(paginas(fin.get('fuentes', [])))
        medidas.append(metrica('swu_pagina', any(a <= regla['pagina'] <= b
                              for regla in expected_output['reglas'] for a,b in rangos),
                              'Al menos una página de referencia entre las fuentes del turno final.'))
        if codigos:
            medidas.append(metrica('swu_fichas', codigos <= set(fin.get('cartas', [])),
                                    'Las cartas requeridas se recuperaron en el último turno.'))
    elif codigos:
        opciones = {o['codigo'] for o in fin.get('opciones', [])}
        medidas.append(metrica('swu_opciones', fin.get('interrupcion') == 'elegir_swu'
                               and codigos <= opciones, 'El selector ofrece las identidades de control.'))
    return medidas


def ejecutar(client, destino):
    dataset = sincronizar(client)
    nombre = 'swu-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    destino.mkdir(exist_ok=True, parents=True)
    registro = destino / (nombre + '.jsonl')
    print('Dataset verificado:', DATASET, len(dataset.items), nombre, flush=True)

    def tarea(*, item, **kwargs):
        ident = item.input['id']
        print('Iniciando', ident, flush=True)
        salida = conversar(item.input['turnos'])
        with registro.open('a', encoding='utf-8') as f:
            f.write(json.dumps({'id':ident, 'salida':salida}, ensure_ascii=False) + '\n')
        print('Finalizado', ident, salida['segundos'], 's', flush=True)
        return salida

    meta = dict(modelo=config.MODELO_GENERATIVO, embedding=config.MODELO_EMBEDDINGS,
                reglamento=REGLAMENTO, sha256=ds.HUELLAS['D'], transporte='MCP')
    resultado = dataset.run_experiment(name=nombre, description=DESCRIPCION, task=tarea,
                                       evaluators=[indicadores], max_concurrency=1, metadata=meta)
    client.flush()
    informe = dict(nombre=nombre, dataset=DATASET, dataset_id=dataset.id, configuracion=meta,
                   experimento=resultado.experiment_id, url=resultado.experiment_url,
                   trazas={r.item.input['id']: r.trace_id for r in resultado.item_results})
    with (destino / (nombre + '.json')).open('x', encoding='utf-8') as f:
        json.dump(informe, f, ensure_ascii=False, indent=2)
    print(resultado.experiment_url, flush=True)
    ds.exigir(len(informe['trazas']) == 8 and len(set(informe['trazas'].values())) == 8,
              'Revisar trazas incompletas antes de repetir')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ejecutar', action='store_true', required=True)
    parser.add_argument('--destino', type=Path, default=ROOT / 'resultados' / DATASET)
    args = parser.parse_args()
    logging.disable(logging.WARNING)
    ds.exigir(config.USAR_VERTEX and config.DATABASE_URL and habilitada(), 'Revisar servicios del ensayo')
    client = get_client()
    ds.exigir(client.auth_check(), 'No se pudo verificar Langfuse')
    ejecutar(client, args.destino)


if __name__ == '__main__':
    main()
