"""La observabilidad no duplica ni rompe un turno del grafo."""

from contextlib import contextmanager
from types import SimpleNamespace

import pytest
import langfuse
import langfuse.langchain
import observabilidad


def activar(monkeypatch):
    monkeypatch.setenv('LANGFUSE_ENABLED', '1')
    monkeypatch.setenv('LANGFUSE_PUBLIC_KEY', 'clave-prueba')
    monkeypatch.setenv('LANGFUSE_SECRET_KEY', 'secreto-prueba')


class Grafo:
    def __init__(self, falla=False):
        self.llamadas = []
        self.falla = falla

    def invoke(self, entrada, cfg):
        self.llamadas.append((entrada, cfg))
        if self.falla:
            raise RuntimeError('fallo del grafo')
        return {'ruta': 'reglas', 'origen_router': 'reglas', 'respuesta': 'ok'}


def test_sin_credenciales_invoca_una_vez(monkeypatch):
    monkeypatch.delenv('LANGFUSE_PUBLIC_KEY', raising=False)
    g = Grafo()
    assert observabilidad.invocar(g, {}, {'configurable': {'thread_id': 'a'}})['respuesta'] == 'ok'
    assert len(g.llamadas) == 1


def test_fallo_al_inicializar_no_impide_el_turno(monkeypatch):
    activar(monkeypatch)
    monkeypatch.setattr(langfuse, 'get_client', lambda: (_ for _ in ()).throw(RuntimeError('sin servicio')))
    g = Grafo()
    assert observabilidad.invocar(g, {}, {'configurable': {'thread_id': 'a'}})['respuesta'] == 'ok'
    assert len(g.llamadas) == 1


def test_traza_agrupa_sesion_y_no_repite_si_el_grafo_falla(monkeypatch):
    activar(monkeypatch)
    eventos = []
    class Span:
        def update(self, **kw):
            eventos.append(('update', kw))
    @contextmanager
    def contexto():
        yield Span()
    @contextmanager
    def atributos(**kw):
        eventos.append(('atributos', kw))
        yield
    cliente = SimpleNamespace(start_as_current_observation=lambda **kw: contexto(),
                              flush=lambda: eventos.append(('flush', {})))
    monkeypatch.setattr(langfuse, 'get_client', lambda: cliente)
    monkeypatch.setattr(langfuse, 'propagate_attributes', atributos)
    monkeypatch.setattr(langfuse.langchain, 'CallbackHandler', lambda: object())
    g = Grafo(falla=True)
    with pytest.raises(RuntimeError, match='fallo del grafo'):
        observabilidad.invocar(g, {}, {'configurable': {'thread_id': 'ana'}})
    assert len(g.llamadas) == 1
    assert g.llamadas[0][1]['callbacks']
    assert ('atributos', {'session_id': 'ana', 'trace_name': 'turno-agente', 'tags': ['agente-tcg']}) in eventos
    assert any(e[0] == 'flush' for e in eventos)


def test_observacion_registra_codigo_sin_contenido_sensible(monkeypatch):
    activar(monkeypatch)
    eventos = []
    class Span:
        def update(self, **kw): eventos.append(kw)
    @contextmanager
    def contexto(): yield Span()
    monkeypatch.setattr(langfuse, 'get_client', lambda: SimpleNamespace(
        start_as_current_observation=lambda **kw: contexto()))
    class ErrorHTTP(Exception):
        code = 504
    with pytest.raises(ErrorHTTP):
        with observabilidad.observacion('validacion'):
            raise ErrorHTTP('contenido privado')
    assert eventos == [{'level': 'ERROR', 'status_message': 'ErrorHTTP (HTTP 504)'}]
