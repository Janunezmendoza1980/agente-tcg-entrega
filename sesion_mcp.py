"""Sesión local de lectura reutilizable. El subproceso y su contexto viven en una sola tarea."""
import asyncio
import atexit
from concurrent.futures import Future
from threading import Event, Lock, Thread

from mcp import ClientSession
from mcp.client.stdio import stdio_client


class SesionLocal:
    def __init__(self):
        self._lock = Lock()
        self._hilo = None
        self._lista = Event()
        self._actual = None

    def _arrancar(self):
        try:
            asyncio.run(self._servir())
        finally:
            if self._actual and not self._actual.done():
                self._actual.set_exception(ConnectionError('Sesión MCP interrumpida'))

    async def _servir(self):
        self._bucle = asyncio.get_running_loop()
        self._cola = asyncio.Queue()
        self._lista.set()
        while True:
            solicitud = await self._cola.get()
            if solicitud is None:
                return
            params, _, _, limite, self._actual = solicitud
            try:
                async with stdio_client(params) as streams:
                    async with ClientSession(*streams) as sesion:
                        await asyncio.wait_for(sesion.initialize(), limite)
                        while solicitud:
                            _, nombre, datos, limite, self._actual = solicitud
                            resultado = await asyncio.wait_for(sesion.call_tool(nombre, datos), limite)
                            self._actual.set_result(resultado)
                            self._actual = None
                            # No retener la consulta ni el resultado durante el reposo.
                            del datos, resultado
                            solicitud = None
                            solicitud = await self._cola.get()
                        return
            except Exception:
                if self._actual and not self._actual.done():
                    self._actual.set_exception(ConnectionError('Sesión MCP interrumpida'))
                self._actual = None
                if solicitud is None:
                    return

    def consultar(self, params, nombre, datos, limite):
        # Una solicitud en vuelo. Nunca se cruzan resultados de dos usuarios.
        if not self._lock.acquire(timeout=limite):
            raise TimeoutError('MCP ocupado')
        try:
            if self._hilo is None or not self._hilo.is_alive():
                self._lista.clear()
                self._hilo = Thread(target=self._arrancar, daemon=True, name='mcp-lectura')
                self._hilo.start()
                if not self._lista.wait(limite):
                    raise TimeoutError('MCP no disponible')
            respuesta = Future()
            item = (params, nombre, datos, limite, respuesta)
            self._bucle.call_soon_threadsafe(self._cola.put_nowait, item)
            return respuesta.result(timeout=limite)
        finally:
            self._lock.release()

    def cerrar(self):
        if self._hilo and self._hilo.is_alive():
            try:
                self._bucle.call_soon_threadsafe(self._cola.put_nowait, None)
                self._hilo.join(timeout=3)
            except RuntimeError:
                pass


local = SesionLocal()
atexit.register(local.cerrar)
