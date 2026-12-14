"""Mide tres consultas reales de referencia; consume créditos de Vertex."""
import json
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
from observabilidad import invocar
from servicios import servicios_reales


def main():
    selected = {'magic_mano', 'lorcana_lore', 'onepiece_mazo'}
    cases = json.loads((ROOT / 'docs' / 'casos-langfuse-v1.json').read_text(encoding='utf-8'))
    cases = [c for c in cases if c['id'] in selected]
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'docs' / 'evidencias' / f'latencia-{stamp}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'casos': []}
    grafo = construir_grafo(servicios_reales(), InMemorySaver())
    for case in cases:
        print('Midiendo', case['id'], flush=True)
        thread = 'latencia-' + uuid4().hex
        start = time.monotonic()
        try:
            result = invocar(grafo, {'pregunta': case['pregunta'], 'rutas_imagenes': [],
                                     'ruta_audio': None, 'quiere_voz': False},
                             {'configurable': {'thread_id': thread}})
            row = {'id': case['id'], 'hilo': thread, 'segundos': round(time.monotonic()-start, 2),
                   'ruta': result.get('ruta'), 'origen_router': result.get('origen_router'),
                   'validacion': result.get('validacion_respuesta'), 'respuesta': result.get('respuesta'),
                   'fuentes': result.get('fuentes', []), 'advertencias': result.get('advertencias_reglas', [])}
        except Exception as exc:
            row = {'id': case['id'], 'hilo': thread, 'segundos': round(time.monotonic()-start, 2),
                   'error_tipo': type(exc).__name__}
        report['casos'].append(row)
        out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print('Resultados:', out, flush=True)


if __name__ == '__main__':
    main()
