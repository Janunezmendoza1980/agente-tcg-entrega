"""Trazas opcionales de LangFuse; el agente sigue funcionando si falla el SDK."""

import logging
import os
from contextlib import ExitStack, contextmanager

log = logging.getLogger(__name__)


def habilitada():
    import control_tcg
    if control_tcg.web() and not control_tcg.voz_permitida():
        return False
    return (os.getenv('LANGFUSE_ENABLED', '1') == '1'
            and bool(os.getenv('LANGFUSE_PUBLIC_KEY'))
            and bool(os.getenv('LANGFUSE_SECRET_KEY')))


@contextmanager
def observacion(nombre, tipo='span', **kwargs):
    stack = ExitStack()
    span = None
    if habilitada():
        try:
            from langfuse import get_client
            span = stack.enter_context(get_client().start_as_current_observation(
                name=nombre, as_type=tipo, **kwargs))
        except Exception:
            try:
                stack.close()
            except Exception:
                pass
            log.warning('No se pudo iniciar una observación de LangFuse.')
    try:
        yield span
    except Exception as error:
        # Registrar solo categoría y código evita enviar contenido de usuario.
        codigo = getattr(error, 'code', None) or getattr(error, 'status_code', None)
        detalle = type(error).__name__
        if isinstance(codigo, int):
            detalle += f' (HTTP {codigo})'
        actualizar(span, level='ERROR', status_message=detalle)
        raise
    finally:
        try:
            stack.close()
        except Exception:
            log.warning('No se pudo cerrar una observación de LangFuse.')


def actualizar(span, **kwargs):
    if span is not None:
        try:
            span.update(**kwargs)
        except Exception:
            log.warning('No se pudo actualizar una observación de LangFuse.')


def invocar(grafo, entrada, cfg):
    """Una traza por invocación; una reanudación genera otra con la misma sesión."""
    if not habilitada():
        return grafo.invoke(entrada, cfg)
    stack = ExitStack()
    root = client = None
    config_llamada = dict(cfg)
    try:
        from langfuse import get_client, propagate_attributes
        from langfuse.langchain import CallbackHandler
        client = get_client()
        thread_id = str(cfg.get('configurable', {}).get('thread_id', 'sin-hilo'))
        root = stack.enter_context(client.start_as_current_observation(name='turno-agente', as_type='span'))
        stack.enter_context(propagate_attributes(session_id=thread_id, trace_name='turno-agente', tags=['agente-tcg']))
        config_llamada['callbacks'] = list(cfg.get('callbacks', [])) + [CallbackHandler()]
    except Exception:
        try:
            stack.close()
        except Exception:
            pass
        stack = ExitStack()
        client = root = None
        config_llamada = dict(cfg)
        log.warning('LangFuse no está disponible; el agente continuará sin trazas.')
    try:
        resultado = grafo.invoke(entrada, config_llamada)
        if isinstance(resultado, dict):
            actualizar(root, metadata={'ruta': resultado.get('ruta') or 'sin-ruta',
                                       'origen_router': resultado.get('origen_router') or 'desconocido',
                                       'validacion': resultado.get('validacion_respuesta') or 'no-aplica'})
        return resultado
    finally:
        try:
            stack.close()
            if client is not None:
                client.flush()
        except Exception:
            log.warning('No se pudieron enviar las trazas a LangFuse.')
