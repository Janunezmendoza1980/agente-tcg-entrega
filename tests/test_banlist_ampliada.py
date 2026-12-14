"""Búsqueda por identificador y nombre, sin conectarse a una base externa."""
import banlist_db
from herramienta import formatear_banlist

ROWS = [
    ('op03 040 nami', 'OP03-040 Nami', 'torneos', 'prohibida', 'fuente', '2026-12-14', None),
    ('op04 001 nami', 'OP04-001 Nami', 'torneos', 'prohibida', 'fuente', '2026-12-14', None),
    ('ex1 066 analog youth', 'EX1-066 Analog Youth', 'otro', 'restringida a 1 copia', 'fuente', '2026-12-14', None),
]
class Cursor:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def execute(self, query, args): pass
    def fetchone(self): return (1,)
    def fetchall(self): return ROWS
class Connection:
    def __enter__(self): return self
    def __exit__(self, *args): pass
    def set_session(self, **kwargs): pass
    def cursor(self): return Cursor()

def test_codigo_y_nombre_unico(monkeypatch):
    monkeypatch.setattr(banlist_db, 'conexion', Connection)
    assert banlist_db.consultar('juego', 'OP03-040')['carta'] == 'OP03-040 Nami'
    assert banlist_db.consultar('juego', 'EX1-066')['restricciones'][0]['estado'] == 'restringida a 1 copia'
    assert banlist_db.consultar('juego', 'Analog Youth')['ambigua']

def test_nombre_ambiguo_no_elige_carta(monkeypatch):
    monkeypatch.setattr(banlist_db, 'conexion', Connection)
    result = banlist_db.consultar('juego', 'Nami')
    assert result['ambigua'] and len(result['candidatas']) == 2
    assert 'indica su código' in formatear_banlist(result)

def test_lista_filtrada_por_formato(monkeypatch):
    monkeypatch.setattr(banlist_db, 'conexion', Connection)
    result = banlist_db.consultar('juego', formato='otro')
    assert [c['carta'] for c in result['lista']] == ['EX1-066 Analog Youth']
