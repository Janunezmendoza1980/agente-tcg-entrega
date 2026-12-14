"""Prueba casos de cartas inventadas con ruta fijada y el grafo real."""
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config
from grafo import construir_grafo
from langgraph.checkpoint.memory import InMemorySaver
from servicios import servicios_reales


def main():
    # Las trazas de esta evaluación se guardan en la evidencia local.
    os.environ['LANGFUSE_ENABLED'] = '0'
    all_cases = json.loads((ROOT / 'docs' / 'casos-recuperacion-v2.json').read_text(encoding='utf-8'))
    selected = {'n_cyb_carta', 'n_fab_carta', 'n_swu_carta'}
    cases = [case for case in all_cases if case['id'] in selected]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'docs' / 'evidencias' / f'sin-respuesta-{stamp}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'casos': []}
    for case in cases:
        print('Probando', case['id'], flush=True)
        s = servicios_reales()
        s.juegos = lambda case=case: [case['juego']]
        s.decidir = lambda consulta, historial, juegos, case=case: {'ruta': 'reglas', 'juego': case['juego']}
        graph = construir_grafo(s, InMemorySaver())
        start = time.monotonic()
        try:
            result = graph.invoke({'pregunta': case['pregunta'], 'rutas_imagenes': [],
                                   'ruta_audio': None, 'quiere_voz': False},
                                  {'configurable': {'thread_id': 'eval-sin-respuesta-' + uuid4().hex}})
            row = {'caso': case, 'segundos': round(time.monotonic()-start, 2),
                   'respuesta': result.get('respuesta'), 'validacion': result.get('validacion_respuesta'),
                   'fuentes': result.get('fuentes', [])}
        except Exception as exc:
            row = {'caso': case, 'segundos': round(time.monotonic()-start, 2), 'error_tipo': type(exc).__name__}
        report['casos'].append(row)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Resultados:', out, flush=True)


if __name__ == '__main__':
    main()
