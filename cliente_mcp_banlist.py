"""Cliente MCP síncrono para el grafo, con stdio local o Streamable HTTP."""

import asyncio
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import AsyncExitStack
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client
from observabilidad import observacion, actualizar
from latencia import CachePublica
from codigos_swu import codigo
from datetime import date

_fichas = CachePublica(512, 300)
_listas = CachePublica(16, 30)


class ErrorMCP(RuntimeError):
    """El servidor no pudo completar la consulta."""


def _entorno_servidor():
    # El SDK MCP no hereda todas las variables del proceso; el servidor solo
    # necesita la URL de lectura, también cuando no existe un archivo .env.
    return {'MCP_TRANSPORT': 'stdio', 'DATABASE_URL': os.getenv('DATABASE_URL', '')}


class CacheJuegos:
    """Evita iniciar el servidor MCP en cada turno para la misma lista."""
    def __init__(self, consultar, ttl=60, reloj=time.monotonic):
        self.consultar = consultar
        self.ttl = ttl
        self.reloj = reloj
        self.lock = threading.Lock()
        self.valor = None
        self.vence = 0

    def obtener(self):
        with self.lock:
            if self.valor is not None and self.reloj() < self.vence:
                return list(self.valor)
            valor = self.consultar()  # Los fallos no se guardan en la caché.
            self.valor = list(valor)
            self.vence = self.reloj() + max(0, self.ttl)
            return list(self.valor)


async def _consultar(nombre, argumentos):
    timeout = float(os.getenv('MCP_BANLIST_TIMEOUT', '20'))
    url = os.getenv('MCP_BANLIST_URL', '').strip()
    async with AsyncExitStack() as stack:
        if url:
            from urllib.parse import urlparse
            parsed = urlparse(url)
            if parsed.scheme not in ('http', 'https') or not parsed.hostname:
                raise ErrorMCP('La URL del servidor MCP no es válida.')
            streams = await stack.enter_async_context(streamablehttp_client(url, timeout=timeout, sse_read_timeout=timeout))
        else:
            ruta = Path(__file__).resolve().with_name('mcp_banlist.py')
            params = StdioServerParameters(command=sys.executable, args=['-u', str(ruta)],
                                           cwd=str(ruta.parent), env=_entorno_servidor())
            streams = await stack.enter_async_context(stdio_client(params))
        session = await stack.enter_async_context(ClientSession(streams[0], streams[1]))
        await session.initialize()
        response = await session.call_tool(nombre, argumentos)
        return _contenido(response)


def _contenido(response):
    if response.isError:
        raise ErrorMCP('La herramienta MCP no pudo completar la consulta.')
    if response.structuredContent is not None:
        return response.structuredContent
    for item in response.content:
        if item.type == 'text':
            return json.loads(item.text)
    raise ErrorMCP('El servidor MCP devolvió una respuesta vacía.')


def llamar(nombre, argumentos=None):
    async def ejecutar():
        return await asyncio.wait_for(_consultar(nombre, argumentos or {}),
                                      timeout=float(os.getenv('MCP_BANLIST_TIMEOUT', '20')))
    def run():
        return asyncio.run(ejecutar())
    try:
        if not os.getenv('MCP_BANLIST_URL','').strip() and os.getenv('MCP_REUTILIZAR','1')=='1':
            from sesion_mcp import local
            ruta = Path(__file__).resolve().with_name('mcp_banlist.py')
            params = StdioServerParameters(command=sys.executable, args=['-u',str(ruta)],
                                            cwd=str(ruta.parent), env=_entorno_servidor())
            return _contenido(local.consultar(params,nombre,argumentos or {},
                                              float(os.getenv('MCP_BANLIST_TIMEOUT','20'))))
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return run()
        with ThreadPoolExecutor(max_workers=1) as pool:
            return pool.submit(run).result()
    except ErrorMCP:
        raise
    except Exception as exc:
        servicio = 'cartas SWU' if nombre.endswith('_swu') else 'banlist'
        raise ErrorMCP(f'No se puede conectar con la herramienta de {servicio} en este momento.') from exc


def consultar_banlist(args):
    if not isinstance(args, dict) or not isinstance(args.get('juego'), str) or not args['juego'].strip():
        raise ValueError('Es necesario indicar el juego.')
    with observacion('mcp_consultar_banlist', 'tool') as span:
        # Solo listas completas de juegos públicos. No almacenar consultas particulares.
        from router_mixto import ALIAS
        juego = args.get('juego')
        publica = juego in ALIAS and args.get('carta') is None and args.get('formato') is None
        resultado = _listas.obtener(juego) if publica else None
        if resultado is None:
            resultado = llamar('consultar_banlist', args)
            if publica and resultado.get('lista'):
                _listas.guardar(juego, resultado)
        actualizar(span, metadata={'juego': args.get('juego') or 'sin-juego',
                                   'encontrada': str(resultado.get('encontrada', 'lista'))})
        return resultado


def listar_juegos():
    return llamar('listar_juegos_banlist')['juegos']


def buscar_cartas_swu(consulta, idioma='es', tipo=None, limite=8, coleccion=None):
    with observacion('mcp_buscar_cartas_swu', 'tool') as span:
        datos = llamar('buscar_cartas_swu', dict(consulta=consulta, idioma=idioma,
                                                tipo=tipo, limite=limite, **({'coleccion': coleccion} if coleccion else {})))
        actualizar(span, metadata={'estado': datos['estado'], 'total': datos['total']})
        return datos


def consultar_cartas_swu(referencias, idioma='es', detalle='completo'):
    with observacion('mcp_consultar_cartas_swu', 'tool') as span:
        # No usar una ficha cacheada para saltarse la comprobación de título + código.
        ref = referencias[0] if isinstance(referencias,list) and len(referencias)==1 else None
        clave = codigo(ref) if isinstance(ref,str) else ''
        contexto = (date.today(), idioma, detalle)
        ficha = _fichas.obtener((contexto,clave)) if clave else None
        if ficha:
            uid = ficha['carta_id']
            datos = dict(resultados=[dict(estado='identificada',total=1,carta_id=uid)],fichas={uid:ficha})
        else:
            datos = llamar('consultar_cartas_swu', dict(referencias=referencias, idioma=idioma,
                                                       detalle=detalle))
            for carta in datos['fichas'].values():
                _fichas.guardar((contexto,carta['codigo_ref']),carta)
        actualizar(span, metadata={'solicitadas': len(datos['resultados']),
                                   'cache':bool(ficha),
                                   'identidades': len(datos['fichas'])})
        return datos
