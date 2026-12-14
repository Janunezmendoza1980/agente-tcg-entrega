"""Contrato MCP y respuesta del grafo sin conectar a Neon."""

import asyncio
import json

from langgraph.checkpoint.memory import InMemorySaver
from mcp.shared.memory import create_connected_server_and_client_session

import banlist_db
from cliente_mcp_banlist import _entorno_servidor
from cliente_mcp_banlist import ErrorMCP
from conftest import servicios_falsos
from grafo import construir_grafo
from mcp_banlist import mcp


def test_el_servidor_stdio_recibe_la_url_sin_archivo_env(monkeypatch):
    monkeypatch.setenv('DATABASE_URL', 'postgresql://ejemplo')
    assert _entorno_servidor() == {'MCP_TRANSPORT': 'stdio', 'DATABASE_URL': 'postgresql://ejemplo'}


def test_servidor_publica_y_ejecuta_las_herramientas(monkeypatch):
    monkeypatch.setattr(banlist_db, 'juegos', lambda: ['magic_the_gathering'])
    monkeypatch.setattr(banlist_db, 'consultar', lambda juego, carta, formato: {
        'juego': juego, 'carta': carta, 'formato_solicitado': formato,
        'encontrada': False, 'estado': 'desconocida',
    })

    async def comprobar():
        async with create_connected_server_and_client_session(mcp) as session:
            herramientas = await session.list_tools()
            assert {'consultar_banlist', 'listar_juegos_banlist'} <= {t.name for t in herramientas.tools}
            resultado = await session.call_tool('consultar_banlist', {
                'juego': 'magic_the_gathering', 'carta': 'Carta ausente', 'formato': 'Modern'
            })
            assert not resultado.isError
            datos = resultado.structuredContent or json.loads(resultado.content[0].text)
            assert datos['estado'] == 'desconocida'
            juegos = await session.call_tool('listar_juegos_banlist', {})
            datos_juegos = juegos.structuredContent or json.loads(juegos.content[0].text)
            assert datos_juegos['juegos'] == ['magic_the_gathering']

    asyncio.run(comprobar())


def test_caida_de_mcp_devuelve_mensaje_util():
    def fallo(_):
        raise ErrorMCP('sin conexión')
    servicios, _ = servicios_falsos(
        decisiones=[{'ruta': 'banlist', 'juego': 'magic_the_gathering', 'carta': 'The One Ring'}],
        banlist=fallo,
    )
    grafo = construir_grafo(servicios, InMemorySaver())
    result = grafo.invoke({'pregunta': '¿Está prohibida?', 'rutas_imagenes': [],
                           'ruta_audio': None, 'quiere_voz': False},
                          {'configurable': {'thread_id': 'test'}})
    assert 'no puedo consultar la banlist' in result['respuesta']
