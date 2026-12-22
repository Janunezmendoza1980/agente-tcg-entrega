"""Recursos de lectura y avisos de progreso. Ningún mensaje se comparte entre turnos."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from contextvars import ContextVar, copy_context
from copy import deepcopy
from threading import Lock
from time import monotonic


class CachePublica:
    """LRU con caducidad y copias independientes. Solo para datos de catálogo públicos."""
    def __init__(self, capacidad, segundos, reloj=monotonic):
        self.capacidad, self.segundos, self.reloj = capacidad, segundos, reloj
        self._datos = OrderedDict()
        self._lock = Lock()

    def obtener(self, clave):
        with self._lock:
            entrada = self._datos.pop(clave, None)
            if entrada is None or entrada[0] <= self.reloj():
                return None
            self._datos[clave] = entrada
            return deepcopy(entrada[1])

    def guardar(self, clave, valor):
        if valor is None:
            return
        with self._lock:
            self._datos[clave] = (self.reloj()+self.segundos, deepcopy(valor))
            self._datos.move_to_end(clave)
            while len(self._datos) > self.capacidad:
                self._datos.popitem(last=False)

    def limpiar(self):
        with self._lock:
            self._datos.clear()


# Las tareas de E/S heredan las trazas y los avisos del turno que las creó.
_TRABAJOS = ThreadPoolExecutor(max_workers=4, thread_name_prefix='lectura-tcg')
avisar = ContextVar('progreso_tcg', default=None)


def anticipar(funcion, *args):
    return _TRABAJOS.submit(copy_context().run, funcion, *args)


def progreso(texto):
    publicar = avisar.get()
    if publicar:
        publicar(texto)
