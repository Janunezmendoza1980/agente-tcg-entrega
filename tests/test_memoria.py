"""Selección explícita del almacenamiento de memoria."""

import pytest

import config
from memoria import abrir_memoria


def test_memoria_sqlite_persiste(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "MEMORIA_BACKEND", "sqlite")
    monkeypatch.setattr(config, "RUTA_CHECKPOINTS", tmp_path / "c.sqlite")
    with abrir_memoria() as saver:
        assert saver is not None
    assert config.RUTA_CHECKPOINTS.exists()


def test_postgres_requiere_url(monkeypatch):
    monkeypatch.setattr(config, "MEMORIA_BACKEND", "postgres")
    monkeypatch.setattr(config, "MEMORIA_DATABASE_URL", None)
    with pytest.raises(ValueError, match="MEMORIA_DATABASE_URL"):
        with abrir_memoria():
            pass


def test_backend_no_valido_no_recurre_a_sqlite(monkeypatch):
    monkeypatch.setattr(config, "MEMORIA_BACKEND", "postgress")
    with pytest.raises(ValueError, match="MEMORIA_BACKEND"):
        with abrir_memoria():
            pass


def test_postgres_usa_pool_con_comprobacion_y_lo_cierra(monkeypatch):
    import langgraph.checkpoint.postgres as postgres
    import psycopg_pool

    registro = {}
    class Pool:
        check_connection = staticmethod(lambda conn: None)
        def __init__(self, **kwargs):
            registro['opciones'] = kwargs
        def __enter__(self):
            return self
        def __exit__(self, *args):
            registro['cerrado'] = True
    class Saver:
        def __init__(self, pool):
            registro['pool'] = pool
        def setup(self):
            registro['setup'] = True

    monkeypatch.setattr(config, 'MEMORIA_BACKEND', 'postgres')
    monkeypatch.setattr(config, 'MEMORIA_DATABASE_URL', 'postgresql://ejemplo')
    monkeypatch.setattr(psycopg_pool, 'ConnectionPool', Pool)
    monkeypatch.setattr(postgres, 'PostgresSaver', Saver)
    with abrir_memoria() as saver:
        assert isinstance(saver, Saver)
        assert registro['opciones']['check'] is Pool.check_connection
        assert registro['opciones']['kwargs']['autocommit'] is True
        assert registro['setup']
    assert registro['cerrado']
