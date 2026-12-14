"""Crea un dataset de evaluación y ejecuta el grafo real en LangFuse.

Usa Neon, MCP, LangFuse y Vertex. Puede consumir créditos. Cada caso usa memoria
en proceso y no escribe conversaciones en PostgreSQL. Las puntuaciones solo
comprueban señales mecánicas; las respuestas requieren revisión humana.
"""
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4, uuid5, NAMESPACE_URL

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config
from langfuse import Evaluation, get_client
from langfuse.api.core.api_error import ApiError
from langgraph.checkpoint.memory import InMemorySaver
from grafo import construir_grafo
from observabilidad import invocar
from servicios import servicios_reales

DATASET = 'agente-tcg-evaluacion-v1'


def crear_dataset(client, cases):
    try:
        dataset = client.get_dataset(DATASET)
    except ApiError as exc:
        if exc.status_code != 404:
            raise
        client.create_dataset(name=DATASET, description='Casos iniciales de reglas, banlist y ambigüedad. Requieren revisión humana.')
        dataset = client.get_dataset(DATASET)
    existentes = {item.id for item in dataset.items}
    for case in cases:
        item_id = str(uuid5(NAMESPACE_URL, f'{DATASET}/{case["id"]}'))
        if item_id in existentes:
            continue
        client.create_dataset_item(dataset_name=DATASET, id=item_id,
                                   input={'id': case['id'], 'pregunta': case['pregunta']},
                                   expected_output=case['esperado'], metadata={'origen': 'casos-langfuse-v1'})
    return client.get_dataset(DATASET)


def tarea(*, item, **kwargs):
    pregunta = item.input['pregunta']
    ident = item.input['id']
    print('Evaluando:', ident, flush=True)
    start = time.monotonic()
    try:
        grafo = construir_grafo(servicios_reales(), InMemorySaver())
        r = invocar(grafo, {'pregunta': pregunta, 'rutas_imagenes': [], 'ruta_audio': None, 'quiere_voz': False},
                    {'configurable': {'thread_id': 'eval-' + uuid4().hex}})
        return {'ruta': r.get('ruta'), 'origen_router': r.get('origen_router'),
                'validacion': r.get('validacion_respuesta'), 'respuesta': r.get('respuesta', ''),
                'fuentes': r.get('fuentes', []), 'segundos': round(time.monotonic()-start, 2)}
    except Exception as exc:
        return {'error_tipo': type(exc).__name__, 'segundos': round(time.monotonic()-start, 2)}


def evaluar_ruta(*, output, expected_output, **kwargs):
    ruta = output.get('ruta') if isinstance(output, dict) else None
    esperado = expected_output.get('ruta') if isinstance(expected_output, dict) else None
    return Evaluation(name='ruta_esperada', value=1 if ruta == esperado else 0,
                      comment='Comparación mecánica de ruta; no mide exactitud de la respuesta.')


def evaluar_fuente(*, output, expected_output, **kwargs):
    documento = expected_output.get('documento') if isinstance(expected_output, dict) else None
    if not documento:
        return []
    fuentes = output.get('fuentes', []) if isinstance(output, dict) else []
    encontrado = any(f.get('documento') == documento for f in fuentes if isinstance(f, dict))
    return Evaluation(name='documento_esperado', value=1 if encontrado else 0,
                      comment='Comprueba solo el nombre del documento en las fuentes; no verifica la página ni el contenido.')


def serializar_resultado(result):
    return {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'dataset': DATASET,
            'experimento_url': result.experiment_url,
            'casos': [{'entrada': r.item.input, 'esperado': r.item.expected_output,
                       'salida': r.output, 'traza_id': r.trace_id,
                       'evaluaciones': [vars(e) for e in r.evaluations]}
                      for r in result.item_results]}


def main():
    cases = json.loads((ROOT / 'docs' / 'casos-langfuse-v1.json').read_text(encoding='utf-8'))
    client = get_client()
    dataset = crear_dataset(client, cases)
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    result = dataset.run_experiment(name=f'evaluacion-inicial-{stamp}', task=tarea,
                                    evaluators=[evaluar_ruta, evaluar_fuente], max_concurrency=1,
                                    description='Ruta y fuente: señales automáticas; exactitud pendiente de revisión humana.')
    client.flush()
    report = serializar_resultado(result)
    out = ROOT / 'docs' / 'evidencias' / f'langfuse-evaluacion-{stamp}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding='utf-8')
    print('Experimento:', result.experiment_url, flush=True)
    print('Resultados:', out, flush=True)


if __name__ == '__main__':
    main()
