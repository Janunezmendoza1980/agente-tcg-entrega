"""Crea dos roles de minimo privilegio y un esquema aislado para la demo.

Escribe las URL resultantes en el archivo privado indicado; nunca imprime claves.
La cuenta de corpus solo lee reglamentos y banlist. La cuenta de memoria tiene
su propio esquema y no recibe privilegios sobre las conversaciones existentes.
"""
import argparse, json, secrets
import sys
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit, urlencode, parse_qsl, quote
import psycopg2
from psycopg2 import sql
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config

parser = argparse.ArgumentParser()
parser.add_argument('archivo_privado', type=Path)
args = parser.parse_args()
if args.archivo_privado.exists():
    raise SystemExit('El archivo privado ya existe; se evita crear otros roles.')
sufijo = secrets.token_hex(4)
rol_lectura = 'tcg_lectura_' + sufijo
rol_memoria = 'tcg_memoria_' + sufijo
esquema = 'tcg_demo_' + sufijo
clave_lectura = secrets.token_urlsafe(32)
clave_memoria = secrets.token_urlsafe(32)
partes = urlsplit(config.DATABASE_URL)
if partes.scheme not in ('postgres', 'postgresql') or not partes.hostname:
    raise ValueError('Se requiere una URL PostgreSQL valida.')
def url_para(user, password, schema=None):
    # El pooler de Neon rechaza search_path en los parámetros de inicio.
    host = partes.hostname.replace('-pooler.', '.') if schema else partes.hostname
    if partes.port: host += ':' + str(partes.port)
    netloc = quote(user, safe='') + ':' + quote(password, safe='') + '@' + host
    query = [(k, v) for k, v in parse_qsl(partes.query, keep_blank_values=True) if k != 'options']
    if schema: query.append(('options', '-csearch_path=' + schema))
    return urlunsplit((partes.scheme, netloc, partes.path, urlencode(query), partes.fragment))
with psycopg2.connect(config.DATABASE_URL, connect_timeout=15) as conn:
    with conn.cursor() as cur:
        cur.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD %s').format(sql.Identifier(rol_lectura)), (clave_lectura,))
        cur.execute(sql.SQL('CREATE ROLE {} LOGIN PASSWORD %s').format(sql.Identifier(rol_memoria)), (clave_memoria,))
        cur.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(esquema)))
        cur.execute(sql.SQL('GRANT USAGE, CREATE ON SCHEMA {} TO {}').format(sql.Identifier(esquema), sql.Identifier(rol_memoria)))
        cur.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(rol_lectura)))
        cur.execute(sql.SQL('GRANT SELECT ON public.documentos_rag, public.banlist_juegos, public.banlist_restricciones TO {}').format(sql.Identifier(rol_lectura)))
args.archivo_privado.parent.mkdir(parents=True, exist_ok=True)
args.archivo_privado.write_text(json.dumps({'DATABASE_URL':url_para(rol_lectura,clave_lectura),
    'MEMORIA_DATABASE_URL':url_para(rol_memoria,clave_memoria,esquema),
    'rol_lectura':rol_lectura,'rol_memoria':rol_memoria,'esquema':esquema}), encoding='utf-8')
print('Roles y esquema aislado creados; credenciales guardadas en archivo privado local.')
