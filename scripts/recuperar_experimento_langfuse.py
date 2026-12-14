"""Recupera el resultado registrado de un experimento de LangFuse."""
import argparse
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # carga la configuración local
from langfuse import get_client


def parse_value(value):
    if isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('experiment_id')
    parser.add_argument('--dias', type=int, default=7)
    args = parser.parse_args()
    client = get_client()
    data = client.api.experiments.list_items(
        from_start_time=datetime.now(timezone.utc)-timedelta(days=args.dias),
        experiment_id=args.experiment_id, limit=100, fields='core,dataset,io,scores')
    rows = []
    for row in data.data:
        rows.append({'entrada': parse_value(row.input), 'esperado': parse_value(row.expected_output),
                     'salida': parse_value(row.output), 'traza_id': row.trace_id,
                     'evaluaciones': [{'name': s.name, 'value': s.value} for s in (row.scores or [])]})
    out = ROOT / 'docs' / 'evidencias' / f'langfuse-recuperado-{args.experiment_id}.json'
    out.write_text(json.dumps({'experiment_id': args.experiment_id, 'casos': rows},
                              ensure_ascii=False, indent=2), encoding='utf-8')
    print(f'Recuperados {len(rows)} casos: {out}')


if __name__ == '__main__':
    main()
