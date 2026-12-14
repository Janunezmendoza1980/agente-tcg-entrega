"""Mide recuperación inicial; consulta Neon y solicita embeddings en Vertex."""
import json
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from reglas_crag import ReglasCRAG


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--casos', type=Path, default=ROOT / 'docs' / 'casos-recuperacion-v1.json')
    args = parser.parse_args()
    cases = json.loads(args.casos.read_text(encoding='utf-8'))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'docs' / 'evidencias' / f'recuperacion-{stamp}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'archivo_casos': args.casos.name, 'casos': []}
    crag = ReglasCRAG()
    try:
        for case in cases:
            print('Consultando', case['id'], flush=True)
            start = time.monotonic()
            try:
                vector = crag._embeddings([case['pregunta']])[0]
                results = crag._buscar(vector, juego=case['juego'])
                found = [{'documento': r['nombre_documento'], 'chunk': r['numero_chunk'],
                          'pagina': r['pagina_inicio'], 'distancia': round(float(r['distancia']), 6)}
                         for r in results]
                row = {'caso': case, 'segundos': round(time.monotonic() - start, 2), 'resultados': found}
            except Exception as exc:
                row = {'caso': case, 'segundos': round(time.monotonic() - start, 2), 'error_tipo': type(exc).__name__}
            report['casos'].append(row)
            out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding='utf-8')
    finally:
        if crag._db is not None:
            crag.db.cerrar()
    print('Resultados:', out, flush=True)


if __name__ == '__main__':
    main()
