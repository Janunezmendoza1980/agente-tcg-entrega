"""Inicializa la tabla de reglamentos sin borrar ni modificar filas existentes."""
import sys
from pathlib import Path
import psycopg

root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root))
import config

if not config.DATABASE_URL:
    raise SystemExit('Configura DATABASE_URL en .env.')
with psycopg.connect(config.DATABASE_URL, connect_timeout=15) as conn:
    conn.execute((root / 'scripts' / 'inicializar_corpus.sql').read_text(encoding='utf-8'))
print('Tabla de reglamentos preparada; no se han borrado datos.')
