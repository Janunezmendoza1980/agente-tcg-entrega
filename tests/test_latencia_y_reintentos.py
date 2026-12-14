"""Reintentos acotados, caché y aviso ante una corrección incompleta."""

import pytest
import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from google import genai
from google.genai import types
from langgraph.checkpoint.memory import InMemorySaver

import clientes
import config
from cliente_mcp_banlist import CacheJuegos, ErrorMCP
from conftest import servicios_falsos
from grafo import construir_grafo
from reglas_crag import ReglasCRAG


class ErrorHTTP(Exception):
    def __init__(self, codigo):
        self.code = codigo
        super().__init__(f'HTTP {codigo}')


@pytest.mark.parametrize('codigo', [400, 401, 403, 404, 429])
def test_errores_no_transitorios_no_se_reintentan(codigo):
    intentos = []
    def fallo():
        intentos.append(1)
        raise ErrorHTTP(codigo)
    with pytest.raises(ErrorHTTP):
        clientes.llamar_gemini('test', fallo, max_intentos=3, dormir=lambda _: None)
    assert len(intentos) == 1


@pytest.mark.parametrize('codigo', [408, 500, 502, 503, 504])
def test_error_transitorio_se_reintenta_de_forma_acotada(codigo):
    intentos, esperas = [], []
    def fallo():
        intentos.append(1)
        raise ErrorHTTP(codigo)
    with pytest.raises(ErrorHTTP):
        clientes.llamar_gemini('test', fallo, max_intentos=2, dormir=esperas.append)
    assert len(intentos) == 2 and esperas == [1]


def test_sdk_sin_reintentos_ocultos():
    opts = clientes.opciones_http_general()
    assert opts.retry_options.attempts == 1
    assert opts.timeout == config.TIMEOUT_API_SEGUNDOS * 1000


def test_sdk_real_y_aplicacion_hacen_dos_peticiones_ante_504(monkeypatch):
    peticiones = []
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get('content-length', 0)))
            peticiones.append(1)
            if len(peticiones) == 1:
                codigo, data = 504, {'error': {'code': 504, 'message': 'timeout', 'status': 'DEADLINE_EXCEEDED'}}
            else:
                codigo, data = 200, {'candidates': [{'content': {'role': 'model', 'parts': [{'text': 'ok'}]}, 'finishReason': 'STOP'}]}
            cuerpo = json.dumps(data).encode()
            self.send_response(codigo)
            self.send_header('content-type', 'application/json')
            self.send_header('content-length', str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
        def log_message(self, *args):
            pass
    monkeypatch.setenv('NO_PROXY', '127.0.0.1')
    monkeypatch.setenv('no_proxy', '127.0.0.1')
    server = HTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        options = clientes.opciones_http_general()
        options.base_url = f'http://127.0.0.1:{server.server_address[1]}'
        cliente = genai.Client(api_key='test', http_options=options)
        response = clientes.llamar_gemini('test',
            lambda: cliente.models.generate_content(model='test', contents='hola'),
            max_intentos=2, dormir=lambda _: None)
        assert response.text == 'ok'
        assert len(peticiones) == 2
    finally:
        server.shutdown()
        server.server_close()


def test_cache_juegos_expira_y_no_conserva_fallos():
    ahora = [0]
    llamadas = []
    def obtener():
        llamadas.append(1)
        if len(llamadas) == 2:
            raise ErrorMCP('caído')
        return ['magic_the_gathering']
    cache = CacheJuegos(obtener, ttl=60, reloj=lambda: ahora[0])
    assert cache.obtener() == ['magic_the_gathering']
    assert cache.obtener() == ['magic_the_gathering'] and len(llamadas) == 1
    ahora[0] = 61
    with pytest.raises(ErrorMCP):
        cache.obtener()
    assert cache.obtener() == ['magic_the_gathering'] and len(llamadas) == 3


def test_no_calcula_embedding_correctivo_innecesario(monkeypatch):
    crag = ReglasCRAG(cliente=object(), db=object())
    llamadas = []
    monkeypatch.setattr(crag, '_embeddings', lambda textos: llamadas.extend(textos) or [object() for _ in textos])
    def fragmentos(inicio, n):
        return [{'documento_id': 'a', 'numero_chunk': i, 'distancia': 0.1, 'nombre_documento': 'd',
                 'pagina_inicio': 1, 'pagina_fin': 1, 'contenido': 'regla', 'juego': 'magic'}
                for i in range(inicio, inicio+n)]
    lotes = iter([fragmentos(0, 4), fragmentos(4, 1)])
    monkeypatch.setattr(crag, '_buscar', lambda *a, **k: next(lotes))
    monkeypatch.setattr(crag, '_evaluar', lambda pregunta, lista: lista)
    monkeypatch.setattr(crag, '_reformular', lambda *a: ['consulta 1', 'consulta 2'])
    monkeypatch.setattr(crag, '_generar', lambda *a: 'respuesta')
    result = crag.consultar('original', juego='magic')
    assert result.estado == 'suficiente'
    assert llamadas == ['original', 'consulta 1']


def test_fallo_correctivo_no_se_presenta_como_busqueda_completa(monkeypatch):
    crag = ReglasCRAG(cliente=object(), db=object())
    fragmento = {'documento_id': 'a', 'numero_chunk': 1, 'distancia': 0.1, 'nombre_documento': 'd',
                 'pagina_inicio': 1, 'pagina_fin': 1, 'contenido': 'regla', 'juego': 'magic'}
    monkeypatch.setattr(crag, '_embeddings', lambda _: [object()])
    monkeypatch.setattr(crag, '_buscar', lambda *a, **k: [fragmento])
    monkeypatch.setattr(crag, '_evaluar', lambda pregunta, lista: lista)
    def fallo(*_):
        raise ErrorHTTP(504)
    monkeypatch.setattr(crag, '_reformular', fallo)
    monkeypatch.setattr(crag, '_generar', lambda *a: 'respuesta')
    resultado = crag.consultar('original', juego='magic')
    assert resultado.estado == 'parcial'
    assert resultado.advertencias and 'no se pudo completar' in resultado.advertencias[0].lower()


def test_correccion_fallida_se_advierte_despues_de_validar():
    from modelos import ResultadoReglas
    def reglas(*_):
        return ResultadoReglas('parcial', respuesta='Respuesta respaldada.',
                               fragmentos=[{'contenido': 'regla'}],
                               advertencias=['No se completó la búsqueda adicional.'])
    s, _ = servicios_falsos(decisiones=[{'ruta': 'reglas'}], reglas=reglas)
    g = construir_grafo(s, InMemorySaver())
    resultado = g.invoke({'pregunta': 'regla', 'rutas_imagenes': [], 'ruta_audio': None, 'quiere_voz': False},
                         {'configurable': {'thread_id': 't'}})
    assert resultado['validacion_respuesta'] == 'respaldada'
    assert 'Respuesta respaldada.' in resultado['respuesta']
    assert 'No se completó la búsqueda adicional.' in resultado['respuesta']
