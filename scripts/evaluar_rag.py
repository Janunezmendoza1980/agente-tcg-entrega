"""Ejecuta un conjunto reducido de preguntas reales contra el CRAG existente.

Usa servicios configurados en .env; las llamadas al proveedor pueden costar.
Los resultados son evidencia bruta, no una calificación automática de calidad.
"""
import json
import sys
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from reglas_crag import ReglasCRAG


def main():
    root = Path(__file__).resolve().parent.parent
    cases = json.loads((root / 'docs' / 'casos-evaluacion-rag.json').read_text(encoding='utf-8'))
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    output = root / 'docs' / 'evidencias' / f'evaluacion-rag-{timestamp}.json'
    output.parent.mkdir(parents=True, exist_ok=True)
    report = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'modelo': config.MODELO_GENERATIVO, 'casos': []}
    crag = ReglasCRAG()
    try:
        for case in cases:
            print('Ejecutando', case['id'], flush=True)
            start = time.monotonic()
            try:
                result = asdict(crag.consultar(case['pregunta'], juego=case['juego']))
                row = {'caso': case, 'segundos': round(time.monotonic() - start, 2), 'resultado': result}
            except Exception as exc:
                row = {'caso': case, 'segundos': round(time.monotonic() - start, 2), 'error_tipo': type(exc).__name__}
            report['casos'].append(row)
            output.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        if crag._db is not None:
            crag.db.cerrar()
    print('Resultados guardados:', output)


if __name__ == '__main__':
    main()
