"""Evalúa afirmaciones respaldadas y contradictorias usando fragmentos reales."""
import json
import argparse
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
import psycopg2

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config
from servicios import servicios_reales


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--casos', type=Path, default=ROOT / 'docs' / 'casos-validador-v2.json')
    cases = json.loads(parser.parse_args().casos.read_text(encoding='utf-8'))
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out = ROOT / 'docs' / 'evidencias' / f'validador-{stamp}.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    report = {'fecha_utc': datetime.now(timezone.utc).isoformat(), 'casos': []}
    s = servicios_reales()
    try:
        with psycopg2.connect(config.DATABASE_URL, connect_timeout=15) as conn:
            conn.set_session(readonly=True)
            with conn.cursor() as cur:
                for case in cases:
                    print('Validando', case['id'], flush=True)
                    start = time.monotonic()
                    try:
                        cur.execute('''SELECT contenido, pagina_inicio, pagina_fin FROM documentos_rag
                                       WHERE juego=%s AND nombre_documento=%s AND numero_chunk=%s''',
                                    (case['juego'], case['documento'], case['chunk']))
                        rows = cur.fetchall()
                        if len(rows) != 1:
                            raise ValueError('Referencia no encontrada o no única.')
                        contenido, inicio, fin = rows[0]
                        fuente = {'documento': case['documento'], 'paginas': str(inicio) if inicio == fin else f'{inicio}-{fin}', 'chunk': case['chunk']}
                        valor = s.validar_respuesta(case['pregunta'], case['respuesta'], [{'fuente': fuente, 'contenido': contenido}])
                        row = {'caso': case, 'resultado': valor, 'segundos': round(time.monotonic()-start, 2)}
                    except Exception as exc:
                        row = {'caso': case, 'error_tipo': type(exc).__name__, 'segundos': round(time.monotonic()-start, 2)}
                    report['casos'].append(row)
                    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    finally:
        print('Resultados:', out, flush=True)


if __name__ == '__main__':
    main()
