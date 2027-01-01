"""
Interfaz web (Streamlit) del asistente de reglas TCG.

Cómo está organizada la navegación (y por qué):

* `st.session_state.thread_id` es la ÚNICA fuente de verdad de qué
  conversación está abierta. Nada más decide el hilo activo.
* Abrir, crear y borrar conversaciones se hace con callbacks `on_click`.
  Los callbacks se ejecutan antes de dibujar la página, así que no hace falta
  ningún `st.rerun()` en la barra lateral. Esto es importante: el valor de
  `st.chat_input` solo existe durante UNA ejecución del script; un `st.rerun()`
  anterior a su procesado lo descarta y la pregunta «se pierde».
* Una conversación nueva es un BORRADOR: no se guarda en el catálogo hasta que
  se envía el primer mensaje. Así no se acumulan conversaciones vacías.
* El hilo activo se guarda también en la URL (`?hilo=...`) para que recargar la
  página no te saque de la conversación.
"""

import inspect
from time import monotonic
import base64
from io import BytesIO
import json
import logging
import os
import re
import shutil
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextvars import copy_context
from queue import Empty, SimpleQueue
from datetime import date, datetime
from pathlib import Path

import streamlit as st
import psycopg
import psycopg2
from psycopg_pool import PoolTimeout
from langgraph.types import Command

import config
from acceso import proteger_interfaz, propietario_heredado
import consumo
import control_tcg as ctl
import panel_tcg
import marca_judgecall as marca
from grafo import construir_grafo
from memoria import abrir_memoria
from observabilidad import invocar as invocar_con_traza
from historial_web import RepositorioWebPostgres, crear_adjunto, referencia_adjunto
from servicios import servicios_reales
import visor_jc
from galeria_swu import formato_respuesta_swu, galeria, seguir_seleccion
from version_app import version
from latencia import avisar


# ------------------------------------------------------------
# CONFIGURACIÓN DE LA PÁGINA
# ------------------------------------------------------------

from idioma_jc import tr, idioma, selector
idioma.set(st.session_state.get('lengua_jc', 'en' if st.query_params.get('lang') == 'en' else 'es'))
st.session_state.setdefault('lengua_jc', idioma.get())
st.set_page_config(
    page_title=tr('JudgeCall · Reglas de TCG', 'JudgeCall · TCG Rules'),
    page_icon=marca.ICONO,
    layout="centered",
    initial_sidebar_state="auto",
)
st.html(f"<style>{marca.ESTILO}</style>")

# Se ejecuta antes de abrir memoria, mostrar conversaciones o inicializar el grafo.
PROPIETARIO = proteger_interfaz(st)
if os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'oidc' and config.MEMORIA_BACKEND != 'postgres':
    st.error(tr('El acceso autenticado requiere memoria PostgreSQL aislada por usuario.', 'Authenticated access requires isolated PostgreSQL memory.'))
    st.stop()
if st.session_state.get('_propietario_autenticado') not in (None, PROPIETARIO):
    st.session_state.clear()
st.session_state['_propietario_autenticado'] = PROPIETARIO

logging.basicConfig(level=logging.INFO)
marca.cabecera(st)
marca.lateral(st)
historial_lateral = st.sidebar.container(key="historial_jc")


try:
    ADMIN = panel_tcg.entrada(st, PROPIETARIO)
except (psycopg.Error, PoolTimeout):
    st.error(tr('No se pudo verificar el acceso y los límites. Inténtalo más tarde.', 'Could not check access and quotas. Try again later.'))
    st.stop()

# Compatibilidad entre versiones de Streamlit: `width="stretch"` sustituye a
# `use_container_width=True` en las versiones recientes.
if "width" in inspect.signature(st.button).parameters:
    ANCHO_COMPLETO = {"width": "stretch"}
else:  # pragma: no cover - versiones antiguas
    ANCHO_COMPLETO = {"use_container_width": True}

PARAMETROS_CHAT_INPUT = inspect.signature(st.chat_input).parameters

TITULO_BORRADOR = tr('Nueva conversación', 'New conversation')
EXTENSIONES_IMAGEN = {".png", ".jpg", ".jpeg", ".webp"}
# El grafo solo admite WAV (ver multimodal.validar_audio).
EXTENSIONES_AUDIO = {".wav"} if ADMIN else set()

SUGERENCIAS = [
    tr('En Star Wars: Unlimited, ¿una unidad rescatada puede activar Emboscada?', 'In Star Wars: Unlimited, can a rescued unit trigger Ambush?'),
    tr('En Magic, ¿está prohibida Ancient Den en Modern?', 'In Magic, is Ancient Den banned in Modern?'),
    tr('En Cyberpunk TCG, ¿cuántas veces puedo hacer mulligan?', 'In Cyberpunk TCG, how many times can I mulligan?'),
]


# ------------------------------------------------------------
# ALMACENAMIENTO DE CONVERSACIONES
# ------------------------------------------------------------

DIRECTORIO_CONVERSACIONES = config.RUTA_CHECKPOINTS.parent / "conversaciones"
ARCHIVO_CATALOGO = DIRECTORIO_CONVERSACIONES / "catalogo.json"

DIRECTORIO_CONVERSACIONES.mkdir(parents=True, exist_ok=True)

# El identificador acaba formando parte de rutas del disco y viene de la URL:
# solo se aceptan los que genera `nuevo_id()`.
ID_VALIDO = re.compile(r"^web-[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


def nuevo_id():
    return "web-" + str(uuid.uuid4())


def directorio_conversacion(thread_id):
    """Carpeta de una conversación; rechaza identificadores sospechosos."""
    if not ID_VALIDO.match(thread_id or ""):
        raise ValueError(f"Identificador de conversación no válido: {thread_id!r}")
    return DIRECTORIO_CONVERSACIONES / thread_id


# ------------------------------------------------------------
# CARGA DEL ASISTENTE
# ------------------------------------------------------------

@st.cache_resource
def cargar_asistente():
    """
    Mantiene abierto el checkpointer configurado durante Streamlit.
    """
    config.RUTA_CHECKPOINTS.parent.mkdir(parents=True, exist_ok=True)

    contexto_saver = abrir_memoria()
    saver = contexto_saver.__enter__()

    grafo = construir_grafo(servicios_reales(), checkpointer=saver)

    return grafo, saver, contexto_saver


grafo, saver, contexto_saver = cargar_asistente()


@st.cache_resource(on_release=lambda repo: repo.cerrar())
def _repositorio_web(propietario, anterior):
    return RepositorioWebPostgres(config.MEMORIA_DATABASE_URL, propietario, anterior)


def repositorio_web():
    return _repositorio_web(PROPIETARIO, propietario_heredado())


# ------------------------------------------------------------
# CATÁLOGO E HISTORIAL (en disco)
# ------------------------------------------------------------

def cargar_catalogo():
    """Recupera el catálogo de conversaciones."""
    if config.MEMORIA_BACKEND == 'postgres':
        return repositorio_web().listar()
    if not ARCHIVO_CATALOGO.exists():
        return []

    try:
        with open(ARCHIVO_CATALOGO, "r", encoding="utf-8") as archivo:
            catalogo = json.load(archivo)
    except (json.JSONDecodeError, OSError):
        return []

    return [c for c in catalogo if isinstance(c, dict) and c.get("thread_id")]


def guardar_catalogo(catalogo):
    """Guarda el catálogo de conversaciones."""
    temporal = ARCHIVO_CATALOGO.with_suffix(".tmp")

    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(catalogo, archivo, ensure_ascii=False, indent=2)

    temporal.replace(ARCHIVO_CATALOGO)


def conversacion_registrada(thread_id):
    return any(c["thread_id"] == thread_id for c in cargar_catalogo())


def registrar_conversacion(thread_id, titulo=None):
    """Registra una conversación o actualiza sus datos."""
    catalogo = cargar_catalogo()
    ahora = datetime.now().isoformat(timespec="seconds")

    conversacion = next((c for c in catalogo if c["thread_id"] == thread_id), None)

    if conversacion is None:
        catalogo.append({
            "thread_id": thread_id,
            "titulo": titulo or TITULO_BORRADOR,
            "created_at": ahora,
            "updated_at": ahora,
        })
    else:
        if titulo:
            conversacion["titulo"] = titulo
        conversacion["updated_at"] = ahora

    guardar_catalogo(catalogo)


def ruta_historial(thread_id):
    return directorio_conversacion(thread_id) / "historial.json"


def cargar_historial(thread_id):
    """Recupera los mensajes de una conversación."""
    if config.MEMORIA_BACKEND == 'postgres':
        try:
            return repositorio_web().leer(thread_id)
        except ValueError:
            return []
    try:
        ruta = ruta_historial(thread_id)
    except ValueError:
        return []

    if not ruta.exists():
        return []

    try:
        with open(ruta, "r", encoding="utf-8") as archivo:
            return json.load(archivo)
    except (json.JSONDecodeError, OSError):
        return []


def guardar_historial(thread_id, mensajes, titulo=None, adjuntos=None):
    """Guarda los mensajes de una conversación (y la registra en el catálogo)."""
    if config.MEMORIA_BACKEND == 'postgres':
        repositorio_web().guardar(thread_id, mensajes, titulo, adjuntos=adjuntos)
        return
    ruta = ruta_historial(thread_id)
    ruta.parent.mkdir(parents=True, exist_ok=True)

    temporal = ruta.with_suffix(".tmp")

    with open(temporal, "w", encoding="utf-8") as archivo:
        json.dump(mensajes, archivo, ensure_ascii=False, indent=2, default=str)

    temporal.replace(ruta)

    registrar_conversacion(thread_id, titulo)


def _guardar_adjunto(archivo, thread_id, subcarpeta, prefijo):
    directorio = directorio_conversacion(thread_id) / subcarpeta
    directorio.mkdir(parents=True, exist_ok=True)

    extension = Path(archivo.name).suffix.lower()
    ruta = directorio / f"{prefijo}_{uuid.uuid4().hex}{extension}"
    ruta.write_bytes(archivo.getvalue())

    return str(ruta)


def guardar_imagen_conversacion(archivo, thread_id):
    """Guarda una imagen dentro de la carpeta de su conversación."""
    return _guardar_adjunto(archivo, thread_id, "imagenes", "imagen")


def guardar_audio_conversacion(archivo, thread_id):
    """
    Guarda el audio de la pregunta junto a su conversación. (Antes iba a un
    archivo temporal que el sistema podía borrar mientras el estado del grafo
    seguía apuntando a él.)
    """
    return _guardar_adjunto(archivo, thread_id, "audios", "audio")


def eliminar_conversacion(thread_id):
    """Elimina una conversación y sus datos asociados."""
    directorio = directorio_conversacion(thread_id)  # valida el id
    if config.MEMORIA_BACKEND == 'postgres' and not repositorio_web().pertenece(thread_id):
        raise PermissionError(tr('La conversación no está disponible.', 'Conversation unavailable.'))

    # 1. Checkpoints y escrituras de LangGraph (la memoria del hilo).
    if config.MEMORIA_BACKEND == 'postgres':
        repositorio_web().eliminar_con_memoria(thread_id)
    else:
        saver.delete_thread(thread_id)

    # 2. Su carpeta (historial, imágenes y audios).
    if directorio.exists():
        shutil.rmtree(directorio)

    # 3. El catálogo y el historial de la interfaz.
    if config.MEMORIA_BACKEND != 'postgres':
        guardar_catalogo([c for c in cargar_catalogo() if c["thread_id"] != thread_id])


def limpiar_conversaciones_vacias():
    """
    Quita del catálogo las conversaciones sin mensajes (restos de versiones
    anteriores, que guardaban un hilo vacío cada vez que se abría la web).
    """
    if config.MEMORIA_BACKEND == 'postgres':
        return  # El repositorio no guarda conversaciones sin mensajes.
    mantener = []

    for c in cargar_catalogo():
        if cargar_historial(c["thread_id"]):
            mantener.append(c)
            continue

        try:
            directorio = directorio_conversacion(c["thread_id"])
        except ValueError:
            continue  # entrada corrupta: se descarta sin tocar el disco

        if directorio.exists():
            shutil.rmtree(directorio, ignore_errors=True)

    if len(mantener) != len(cargar_catalogo()):
        guardar_catalogo(mantener)


def hilo_mas_reciente_creado(catalogo):
    """El hilo con `created_at` más alto, o None si no queda ninguno."""
    if not catalogo:
        return None
    return max(catalogo, key=lambda c: c.get("created_at", ""))["thread_id"]


def recuperar_confirmacion(thread_id):
    """Comprueba si una conversación tiene una interrupción pendiente."""
    cfg = {"configurable": {"thread_id": thread_id}}

    st.session_state.pendiente = None

    if config.MEMORIA_BACKEND == 'postgres' and not repositorio_web().pertenece(thread_id):
        return

    try:
        snapshot = grafo.get_state(cfg)
    except Exception:
        return

    if not snapshot or not snapshot.tasks:
        return

    for tarea in snapshot.tasks:
        if tarea.interrupts:
            st.session_state.pendiente = tarea.interrupts[0].value
            return


# ------------------------------------------------------------
# NAVEGACIÓN (callbacks: se ejecutan ANTES de dibujar la página)
# ------------------------------------------------------------

def abrir_conversacion(thread_id):
    if not conversacion_registrada(thread_id):
        return
    st.session_state.thread_id = thread_id
    st.session_state.mensajes = cargar_historial(thread_id)
    st.session_state.confirmar_borrado_id = None
    recuperar_confirmacion(thread_id)


def nueva_conversacion():
    """Abre un borrador vacío. No se guarda hasta que se envía algo."""
    st.session_state.confirmar_borrado_id = None

    # Si ya estamos en un borrador vacío no hace falta crear otro.
    if (
        not st.session_state.mensajes
        and not conversacion_registrada(st.session_state.thread_id)
    ):
        return

    st.session_state.thread_id = nuevo_id()
    st.session_state.mensajes = []
    st.session_state.pendiente = None


def pedir_borrado(thread_id):
    st.session_state.confirmar_borrado_id = thread_id


def cancelar_borrado():
    st.session_state.confirmar_borrado_id = None


def eliminar_y_navegar(thread_id):
    """
    Borra una conversación. Si era la abierta, pasa a la última creada de las
    que quedan; solo si no queda ninguna se abre un borrador nuevo.
    """
    st.session_state.confirmar_borrado_id = None

    try:
        eliminar_conversacion(thread_id)
    except Exception as error:
        st.session_state.aviso = ("error", f"No se pudo eliminar la conversación: {error}")
        return

    st.session_state.aviso = ('ok', tr('Conversación eliminada.', 'Conversation deleted.'))

    if thread_id != st.session_state.thread_id:
        return  # borrar otra no mueve la que estás viendo

    siguiente = hilo_mas_reciente_creado(cargar_catalogo())

    if siguiente:
        abrir_conversacion(siguiente)
    else:
        st.session_state.thread_id = nuevo_id()
        st.session_state.mensajes = []
        st.session_state.pendiente = None


def usar_sugerencia(texto):
    st.session_state.entrada_pendiente = texto


# ------------------------------------------------------------
# ESTADO DE LA INTERFAZ
# ------------------------------------------------------------

def iniciar_sesion():
    """
    Primera ejecución de una sesión: decide qué conversación abrir.
    Prioridad: la de la URL (`?hilo=`), la última usada y, si no hay ninguna,
    un borrador vacío.
    """
    limpiar_conversaciones_vacias()

    catalogo = cargar_catalogo()
    pedido = st.query_params.get("hilo")

    if pedido and ID_VALIDO.match(pedido) and any(c['thread_id'] == pedido for c in catalogo):
        thread_id = pedido
    elif catalogo:
        thread_id = max(catalogo, key=lambda c: c.get("updated_at", ""))["thread_id"]
    else:
        thread_id = nuevo_id()

    st.session_state.thread_id = thread_id
    st.session_state.mensajes = cargar_historial(thread_id)
    recuperar_confirmacion(thread_id)


if "thread_id" not in st.session_state:
    st.session_state.pendiente = None
    iniciar_sesion()

st.session_state.setdefault("mensajes", [])
st.session_state.setdefault("pendiente", None)
st.session_state.setdefault("quiere_voz", False)
st.session_state.setdefault("confirmar_borrado_id", None)
st.session_state.setdefault("entrada_pendiente", None)
st.session_state.setdefault("aviso", None)

# El hilo activo va en la URL: recargar la página no te saca de la conversación.
if st.query_params.get("hilo") != st.session_state.thread_id:
    st.query_params["hilo"] = st.session_state.thread_id


# ------------------------------------------------------------
# FUNCIONES DEL GRAFO
# ------------------------------------------------------------

def invocar(entrada, cfg, autorizacion):
    """Invoca el grafo y devuelve el resultado o la interrupción."""
    if config.MEMORIA_BACKEND == 'postgres' and not repositorio_web().pertenece(cfg['configurable']['thread_id']):
        raise PermissionError(tr('La conversación no está disponible.', 'Conversation unavailable.'))
    # La interfaz solo recibe nombres de etapas. El trabajo no accede a Streamlit.
    primera = isinstance(entrada, dict) and len(st.session_state.mensajes) == 1
    cola = SimpleQueue()
    def ejecutar():
        token = avisar.set(cola.put)
        try:
            with ctl.ejecutar(autorizacion) as resumen:
                resultado = invocar_con_traza(grafo, entrada, cfg)
                resumen['juego'] = resultado.get('juego_actual')
                if primera and not entrada.get('pregunta') and autorizacion and not autorizacion[2] and '__interrupt__' not in resultado:
                    from titulos_jc import resumir
                    resultado['titulo_jc'] = resumir(resultado.get('texto_audio') or resultado.get('consulta'), idioma.get())
                return resultado
        finally:
            avisar.reset(token)

    etiqueta = 'Retomando la consulta…' if isinstance(entrada, Command) else 'Procesando la consulta…'
    panel = st.empty()
    marca.progreso(panel, etiqueta)
    ultimo = monotonic()
    paso = etiqueta
    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='turno-tcg') as pool:
            tarea = pool.submit(copy_context().run, ejecutar)
            while not tarea.done():
                try:
                    paso = cola.get(timeout=0.08)
                except Empty:
                    pass
                if paso != etiqueta and monotonic() - ultimo >= 0.45:
                    etiqueta = paso
                    marca.progreso(panel, paso + '…')
                    ultimo = monotonic()
            return tarea.result()
    finally:
        panel.empty()


def procesar_resultado(resultado):
    """Gestiona la respuesta final o una petición de confirmación."""
    if "__interrupt__" in resultado:
        st.session_state.pendiente = resultado["__interrupt__"][0].value
        return

    st.session_state.pendiente = None

    ruta_audio_salida = resultado.get("ruta_audio_salida")
    adjuntos = []
    if config.MEMORIA_BACKEND == 'postgres' and ruta_audio_salida:
        ruta = Path(ruta_audio_salida)
        adjunto = crear_adjunto(ruta.name, ruta.read_bytes(), 'audio_salida')
        adjuntos.append(adjunto)
        ruta_audio_salida = referencia_adjunto(adjunto)

    nuevo_mensaje = {
        "role": "assistant",
        "juego": resultado.get("juego_actual"),
        'content': resultado.get('respuesta') or tr('(sin respuesta)', '(no answer)'),
        "galeria_swu": resultado.get("galeria_swu") or [],
        "aclaraciones_swu": [
            {"codigo": c["codigo_ref"], "idioma": n["idioma"], "texto": n["texto"]}
            for c in resultado.get("fichas_swu", []) for n in c.get("notas", [])
            if n.get("categoria") == "aclaracion" and n.get("texto") and n.get("idioma")
        ] if resultado.get("solo_ficha") else [],
        "fuentes": resultado.get("fuentes") or [],
        "ruta_resultado": resultado.get("ruta_resultado"),
        "ruta_audio_salida": ruta_audio_salida,
        "resumen_voz": resultado.get("resumen_voz"),
        "textos_imagenes": resultado.get("textos_imagenes") or [],
        "texto_audio": resultado.get("texto_audio"),
    }
    mensajes = [*st.session_state.mensajes, nuevo_mensaje]
    guardar_historial(st.session_state.thread_id, mensajes, titulo=resultado.get('titulo_jc'), adjuntos=adjuntos)
    st.session_state.mensajes = mensajes
    st.session_state.jc_nuevo = (st.session_state.thread_id, len(mensajes) - 1)


def reanudar(decision):
    """Reanuda el grafo después de una confirmación del usuario."""
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}
    try:
        permiso = ctl.iniciar(PROPIETARIO,consulta=False)
        resultado = invocar(Command(resume=decision), cfg, permiso)
    except ctl.Limite as error:
        st.warning(str(error))
        st.stop()
    procesar_resultado(resultado)


def titulo_desde(texto, hay_imagenes, hay_audio):
    """El título de una conversación sale de su primer mensaje."""
    titulo = (texto or "").replace("\n", " ").strip()

    if not titulo:
        titulo = tr('Consulta con imagen', 'Image question') if hay_imagenes else tr('Nota de voz', 'Voice message')

    return titulo[:55] + "..." if len(titulo) > 55 else titulo


def preparar_turno(texto, imagenes, audio, permiso=None):
    """
    Guarda la pregunta del usuario (y sus adjuntos) y devuelve la entrada del
    grafo. La conversación entra en el catálogo con este primer mensaje.
    """
    thread_id = st.session_state.thread_id
    era_borrador = not conversacion_registrada(thread_id)

    rutas_imagenes = [guardar_imagen_conversacion(a, thread_id) for a in imagenes]
    ruta_audio = guardar_audio_conversacion(audio, thread_id) if audio else None

    adjuntos = []
    imagenes_historial = rutas_imagenes
    audio_historial = ruta_audio
    if config.MEMORIA_BACKEND == 'postgres':
        imagenes_historial = []
        for ruta in rutas_imagenes:
            archivo = Path(ruta)
            adjunto = crear_adjunto(archivo.name, archivo.read_bytes(), 'imagen')
            adjuntos.append(adjunto)
            imagenes_historial.append(referencia_adjunto(adjunto))
        if ruta_audio:
            archivo = Path(ruta_audio)
            adjunto = crear_adjunto(archivo.name, archivo.read_bytes(), 'audio_entrada')
            adjuntos.append(adjunto)
            audio_historial = referencia_adjunto(adjunto)

    nuevo_mensaje = {
        "role": "user",
        "content": texto,
        "imagenes": imagenes_historial,
        "audio": audio_historial,
    }
    mensajes = [*st.session_state.mensajes, nuevo_mensaje]

    titulo = None
    if era_borrador:
        if texto and permiso and not permiso[2]:
            from titulos_jc import resumir
            token = ctl.activo.set(permiso)
            try:
                titulo = resumir(texto, idioma.get())
            finally:
                ctl.activo.reset(token)
        titulo = titulo or titulo_desde(texto, bool(rutas_imagenes), bool(ruta_audio))
    guardar_historial(
        thread_id,
        mensajes,
        titulo=titulo,
        adjuntos=adjuntos,
    )
    st.session_state.mensajes = mensajes

    consumo.registro.nuevo_turno()

    return {
        "pregunta": texto,
        "rutas_imagenes": rutas_imagenes,
        "ruta_audio": ruta_audio,
        "quiere_voz": ADMIN and st.session_state.quiere_voz,
    }


def separar_adjuntos(valor):
    """
    Normaliza lo que devuelve `st.chat_input` (texto o texto + archivos + audio)
    en (texto, imágenes, audio).
    """
    if valor is None:
        return None

    if isinstance(valor, str):
        return valor, [], None

    texto = getattr(valor, "text", "") or ""
    imagenes, audio = [], getattr(valor, "audio", None)

    for archivo in getattr(valor, "files", None) or []:
        extension = Path(archivo.name).suffix.lower()

        if extension in EXTENSIONES_IMAGEN:
            imagenes.append(archivo)
        elif extension in EXTENSIONES_AUDIO and audio is None:
            audio = archivo
        else:
            st.toast(f"Se ha ignorado «{archivo.name}»: formato no admitido.", icon="⚠️")

    return texto, imagenes, audio


def escapar_markdown(texto):
    return re.sub(r"([\\`*_{}\[\]()#+\-.!|<>~$:])", r"\\\1", texto or "")


# ------------------------------------------------------------
# BARRA LATERAL
# ------------------------------------------------------------

def etiqueta_grupo(iso):
    try:
        dias = (date.today() - datetime.fromisoformat(iso).date()).days
    except (TypeError, ValueError):
        return tr('Anteriores', 'Earlier')

    if dias <= 0:
        return tr('Hoy', 'Today')
    if dias == 1:
        return tr('Ayer', 'Yesterday')
    if dias <= 7:
        return tr('Últimos 7 días', 'Last 7 days')
    return tr('Anteriores', 'Earlier')


def fila_conversacion(conversacion, activa):
    thread_id = conversacion["thread_id"]
    titulo = conversacion.get("titulo") or TITULO_BORRADOR

    if st.session_state.confirmar_borrado_id == thread_id:
        with st.container(border=True):
            st.markdown(tr('**¿Eliminar esta conversación?**', '**Delete this conversation?**'))
            st.caption(
                f'«{escapar_markdown(titulo)}». ' + tr('Se borrarán sus mensajes, imágenes, audios y memoria.', 'Messages, images, audio and memory will be deleted.')
            )

            col_si, col_no = st.columns(2)
            col_si.button(
                tr('Eliminar', 'Delete'), key=f"si_borrar_{thread_id}", type="primary",
                on_click=eliminar_y_navegar, args=(thread_id,), **ANCHO_COMPLETO,
            )
            col_no.button(
                tr('Cancelar', 'Cancel'), key=f"no_borrar_{thread_id}",
                on_click=cancelar_borrado, **ANCHO_COMPLETO,
            )
        return

    col_titulo, col_borrar = st.columns([6, 1], vertical_alignment="center", gap="small")

    col_titulo.button(
        escapar_markdown(titulo),
        icon=":material/chat:",
        key=f"abrir_{thread_id}",
        type="secondary" if activa else "tertiary",
        help=titulo,
        on_click=abrir_conversacion,
        args=(thread_id,),
        **ANCHO_COMPLETO,
    )
    col_borrar.button(
        "", icon=":material/delete_outline:", key=f"borrar_{thread_id}", type="tertiary",
        help=tr('Eliminar conversación', 'Delete conversation'), on_click=pedir_borrado, args=(thread_id,),
    )


with historial_lateral:
    st.button(
        tr('Nueva conversación', 'New conversation'),
        key="nueva_conversacion",
        type="primary",
        icon=":material/add:",
        on_click=nueva_conversacion,
        **ANCHO_COMPLETO,
    )

with historial_lateral.container(key="lista_jc"):

    catalogo = sorted(cargar_catalogo(), key=lambda c: c.get("updated_at", ""), reverse=True)
    activo = st.session_state.thread_id
    grupo_anterior = None

    for conversacion in catalogo:
        grupo = etiqueta_grupo(conversacion.get("updated_at"))

        if grupo != grupo_anterior:
            st.markdown(
                f'<div class="grupo-conversaciones">{grupo}</div>',
                unsafe_allow_html=True,
            )
            grupo_anterior = grupo

        fila_conversacion(conversacion, activa=conversacion["thread_id"] == activo)

    if not catalogo:
        st.caption(tr('Todavía no hay conversaciones guardadas.', 'No saved conversations yet.'))

with st.sidebar:
    ajustes, idioma_col = st.columns([3, 1])
    with idioma_col:
        selector(st)
    with ajustes.expander(tr('Ajustes', 'Settings'), icon=":material/tune:"):
        if ADMIN:
            st.toggle(
                tr('Responder también por voz', 'Also reply by voice'),
                key="quiere_voz",
                help=tr('Genera un audio de máximo 3 frases con la respuesta.', 'Generate an audio reply of up to three sentences.'),
            )
        st.caption(panel_tcg.aviso())
        st.caption(tr('Identificador del hilo', 'Thread ID'))
        st.code(st.session_state.thread_id, language=None)
        st.caption(tr('Cada conversación tiene su propia memoria.', 'Each conversation has its own memory.'))
        st.caption(tr('Versión de la aplicación', 'App version') + f' · {version()}')

    if os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'oidc':
        with st.container(key="cuenta_jc"):
            perfil, salir = st.columns([5, 1], vertical_alignment="center")
            with perfil:
                marca.cuenta(st, ADMIN)
            if salir.button("", help=tr('Cerrar sesión', 'Sign out'), key="cerrar_sesion", type="tertiary", icon=":material/logout:"):
                st.logout()


# ------------------------------------------------------------
# ENTRADA DEL USUARIO
# ------------------------------------------------------------

opciones_entrada = {"disabled": bool(st.session_state.pendiente)}

if "accept_file" in PARAMETROS_CHAT_INPUT:
    opciones_entrada["accept_file"] = "multiple"
    opciones_entrada["file_type"] = sorted(
        e.lstrip(".") for e in EXTENSIONES_IMAGEN | EXTENSIONES_AUDIO
    )

if ADMIN and "accept_audio" in PARAMETROS_CHAT_INPUT:
    opciones_entrada["accept_audio"] = True

valor_chat = st.chat_input(
    tr('Pregunta sobre reglas, cartas o torneos…', 'Ask about rules, cards or tournaments…'),
    **opciones_entrada,
)

entrada_usuario = separar_adjuntos(valor_chat)

if entrada_usuario is None and st.session_state.entrada_pendiente:
    entrada_usuario = (st.session_state.entrada_pendiente, [], None)

st.session_state.entrada_pendiente = None

entrada_grafo = None

if entrada_usuario is not None:
    texto, imagenes, audio = entrada_usuario

    if st.session_state.pendiente:
        st.toast(tr('Resuelve primero la confirmación pendiente.', 'Please respond to the pending confirmation first.'), icon='⚠️')
    elif texto.strip() or imagenes or audio:
        from router_mixto import decidir_por_reglas
        try:
            if len(texto)>4000 or len(imagenes)>5 or any(f.size>config.MAX_IMAGEN_BYTES for f in imagenes):
                raise ctl.Limite("Máximo de 4.000 caracteres y 5 imágenes dentro del tamaño admitido.")
            estatica = not (audio or imagenes or ADMIN) and bool(
                (decidir_por_reglas(texto,['star_wars_unlimited']) or {}).get('solo_ficha'))
            autorizacion = ctl.iniciar(PROPIETARIO,len(imagenes),bool(audio),not estatica,estatica)
            entrada_grafo = preparar_turno(texto, imagenes, audio, autorizacion)
        except ctl.Limite as error:
            st.warning(str(error))


# ------------------------------------------------------------
# CABECERA
# ------------------------------------------------------------

if st.session_state.aviso:
    nivel, mensaje_aviso = st.session_state.aviso
    st.session_state.aviso = None
    (st.error if nivel == "error" else st.toast)(mensaje_aviso)

titulo_actual = next(
    (
        c.get("titulo")
        for c in cargar_catalogo()
        if c["thread_id"] == st.session_state.thread_id
    ),
    TITULO_BORRADOR,
)

conversacion_vacia = not st.session_state.mensajes

# El mismo hueco se vacía antes de invocar el grafo, también al pulsar un ejemplo.
inicio_jc = st.components.v2.component(
    'inicio_jc', html='<span hidden></span>', js=(marca.ASSETS / 'inicio_jc.js').read_text('utf8'))
bienvenida = st.empty()
if conversacion_vacia and not st.session_state.pendiente and entrada_grafo is None:
    with bienvenida.container(key='bienvenida_jc'):
        st.html('<div class="jc-saludo">' + marca.mascota('saludo') +
                tr('<h2>¡Hola! Soy JC, tu árbitro de TCGs.</h2>'
                '<p>Consulta reglas de juego, interacciones entre cartas y su legalidad. '
                'Las normas de torneo solo están disponibles para Star Wars: Unlimited.</p>'
                '<small>Elige un ejemplo o escribe tu propia pregunta en el cuadro inferior.</small></div>',
                   '<h2>Hi! I’m JC, your TCG judge.</h2><p>Ask about gameplay rules, card interactions and legality. Tournament rules are available only for Star Wars: Unlimited.</p><small>Pick an example or type your question in the box below.</small></div>'))
        for i, sugerencia in enumerate(SUGERENCIAS):
            st.button(
                sugerencia, icon=":material/chat:",
                key=f"sugerencia_{i}",
                on_click=usar_sugerencia,
                args=(sugerencia,),
                **ANCHO_COMPLETO,
            )

        st.html(tr('<p class="jc-ayuda">En Star Wars: Unlimited, prueba a escribir parte del nombre '
                'de la carta, su colección o su código. Adjuntar una imagen es opcional.</p>', '<p class="jc-ayuda">For Star Wars: Unlimited, try part of a card name, its set or its code. Images are optional.</p>'))
        inicio_jc(data={'hilo': st.session_state.thread_id}, key='subir_jc')
else:
    bienvenida.empty()
    marca.titulo(st, titulo_actual, st.session_state.mensajes)


# ------------------------------------------------------------
# HISTORIAL DEL CHAT
# ------------------------------------------------------------

def contenido_adjunto(referencia):
    if isinstance(referencia, str) and referencia.startswith('dbasset:'):
        if config.MEMORIA_BACKEND != 'postgres':
            return None
        archivo = repositorio_web().leer_adjunto(st.session_state.thread_id, referencia)
        return bytes(archivo['contenido']) if archivo else None
    ruta = Path(referencia) if referencia else None
    return str(ruta) if ruta and ruta.is_file() else None


def mostrar_adjunto_privado(contenido, tipo):
    """Envía bytes en la sesión, sin publicar rutas globales /media de Streamlit."""
    if os.getenv('APP_AUTH_MODE', 'local').strip().lower() != 'oidc':
        return st.image(contenido, width=160) if tipo == 'imagen' else st.audio(contenido)
    datos = contenido if isinstance(contenido, bytes) else Path(contenido).read_bytes()
    if tipo == 'imagen':
        from PIL import Image
        with Image.open(BytesIO(datos)) as imagen:
            mime = {'PNG': 'image/png', 'JPEG': 'image/jpeg', 'WEBP': 'image/webp'}.get(imagen.format)
        if not mime:
            return
        src = base64.b64encode(datos).decode('ascii')
        st.markdown(f'<img src="data:{mime};base64,{src}" width="160" alt="Imagen adjunta">', unsafe_allow_html=True)
    else:
        src = base64.b64encode(datos).decode('ascii')
        st.markdown(f'<audio controls src="data:audio/wav;base64,{src}"></audio>', unsafe_allow_html=True)


visor_reglas = visor_jc.registrar(st)


def mostrar_mensaje(mensaje, indice):
    es_asistente = mensaje["role"] == "assistant"

    reciente = es_asistente and st.session_state.get('jc_nuevo') == (st.session_state.thread_id, indice)
    avatar = marca.avatar(mensaje.get("content"), reciente) if es_asistente else None
    with st.chat_message(mensaje["role"], avatar=avatar):

        cartas = mensaje.get("galeria_swu") if es_asistente else None
        contenido = mensaje.get("content") or ""
        if es_asistente:
            contenido = formato_respuesta_swu(contenido)
        if cartas:
            clave = f"figuras_{st.session_state.thread_id}_{indice}"
            if len(cartas) <= 2:
                visual, texto = st.columns([1, 3] if len(cartas) == 1 else [2, 3])
                with visual:
                    galeria(cartas, clave)
                texto.markdown(contenido)
            else:
                st.markdown(contenido)
                galeria(cartas, clave)
        elif contenido:
            if es_asistente and len(contenido.split('\n\n',1)[0]) <= 175:
                with st.container(key=f"respuesta_jc_{indice}"):
                    st.markdown(contenido)
            else:
                st.markdown(contenido)

        # Adjuntos de la pregunta del usuario
        imagenes = [contenido for r in mensaje.get("imagenes") or []
                    if (contenido := contenido_adjunto(r)) is not None]

        if imagenes:
            columnas = st.columns(min(len(imagenes), 4))

            for i, ruta in enumerate(imagenes):
                with columnas[i % len(columnas)]:
                    mostrar_adjunto_privado(ruta, 'imagen')

        audio_usuario = contenido_adjunto(mensaje.get("audio")) if ADMIN else None
        if ADMIN and audio_usuario is not None:
            mostrar_adjunto_privado(audio_usuario, 'audio')

        if not es_asistente:
            return

        # Información adicional de las respuestas del asistente
        notas = mensaje.get("aclaraciones_swu") or []
        if notas:
            with st.expander(tr("Aclaraciones de cartas", "Card clarifications") + f" ({len(notas)})"):
                for n in notas:
                    st.caption(f"{n['codigo']} · {n['idioma'].upper()}")
                    st.write(escapar_markdown(n['texto']))

        if mensaje.get("textos_imagenes"):
            with st.expander(tr('Descripción de las imágenes', 'Image descriptions')):
                for i, texto in enumerate(mensaje["textos_imagenes"], start=1):
                    st.markdown(f"**{tr('Imagen','Image')} {i}**")
                    st.write(texto)

        if mensaje.get("texto_audio"):
            with st.expander(tr('Transcripción del audio', 'Audio transcript')):
                st.write(mensaje["texto_audio"])

        fuentes = mensaje.get("fuentes") or []

        if fuentes:
            visor_jc.mostrar(st, fuentes, f"{st.session_state.thread_id}_{indice}", visor_reglas, PROPIETARIO)
            fuentes = [f for f in fuentes if not (f.get('documento') and f.get('extracto'))]
        if fuentes:
            with st.expander(tr("Fuentes consultadas", "Sources") + f" ({len(fuentes)})", icon=":material/menu_book:"):
                for fuente in fuentes:
                    if "documento" in fuente:
                        st.write(
                            f"📄 {fuente['documento']} "
                            + (f"· § {fuente['referencia']} · {tr('pág.', 'p.')} {fuente['paginas']}"
                               if fuente.get('referencia') else f"({tr('pág.','p.')} {fuente['paginas']}, chunk {fuente['chunk']})")
                        )
                    else:
                        titulo = fuente.get("titulo") or tr("Fuente", "Source")
                        url = fuente.get("url")

                        if fuente.get("tipo") == "catalogo_swu" or any(
                            host in str(url).lower() for host in ("api.swu-db.com", "api.swuapi.com", "/api/cards")
                        ):
                            st.text(tr("Catálogo SWU", "SWU catalog") + " · " + titulo)
                        elif url:
                            st.markdown(f"- [{titulo}]({url})")
                        else:
                            st.write(titulo)

        if mensaje.get("ruta_resultado"):
            st.info(tr('Informe guardado en ', 'Report saved to ') + str(mensaje['ruta_resultado']))

        if mensaje.get("resumen_voz"):
            st.caption(mensaje["resumen_voz"])

        audio_salida = contenido_adjunto(mensaje.get("ruta_audio_salida")) if ADMIN else None
        if ADMIN and audio_salida is not None:
            mostrar_adjunto_privado(audio_salida, 'audio')


for indice, mensaje in enumerate(st.session_state.mensajes):
    mostrar_mensaje(mensaje, indice)
st.session_state.pop('jc_nuevo', None)


# ------------------------------------------------------------
# TURNO EN CURSO: la pregunta ya se ve; la respuesta llega después
# ------------------------------------------------------------

if entrada_grafo is not None:
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}

    with st.container(key="turno_jc"):
        with st.container():
            try:
                procesar_resultado(invocar(entrada_grafo, cfg, autorizacion))

            except Exception as error:
                if isinstance(error, (psycopg.OperationalError, psycopg.InterfaceError,
                                      psycopg2.OperationalError, psycopg2.InterfaceError,
                                      PoolTimeout)):
                    mensaje_error = tr('Se ha interrumpido la conexión con la base de datos. '
                                     'Espera unos segundos e inténtalo de nuevo.', 'Database connection interrupted. Try again in a few seconds.')
                else:
                    mensaje_error = str(error) if isinstance(error, ctl.Limite) else tr('No se pudo completar la consulta.', 'Unable to complete your request.')
                st.session_state.mensajes.append({
                    "role": "assistant",
                    "content": mensaje_error,
                    "fuentes": [],
                })

                guardar_historial(
                    st.session_state.thread_id,
                    st.session_state.mensajes,
                )

    # Aquí ya no hay ninguna entrada por procesar: redibujar es seguro.
    st.rerun()


# ------------------------------------------------------------
# AVISO AL PIE Y CONSULTAS PENDIENTES
# ------------------------------------------------------------

def pie_legal():
    st.markdown(
        '<footer class="tcg-footnote" style="border-top:1px solid #34394d;padding:.4rem 0;'
        'margin-top:.25rem;text-align:center;line-height:1.35">'
         + tr('Star Wars © &amp; ™ Lucasfilm Ltd. (Disney). Star Wars™: Unlimited es un juego de '
        'Fantasy Flight Games (FFG). Las imágenes, ilustraciones y marcas pertenecen a '
        'sus respectivos titulares. Este asistente es independiente y no está afiliado, '
        'patrocinado ni avalado por Disney, Lucasfilm o FFG.</footer>', 'Star Wars © &amp; ™ Lucasfilm Ltd. (Disney). Star Wars™: Unlimited is a Fantasy Flight Games (FFG) game. All artwork and trademarks belong to their owners. This independent assistant is not affiliated with, sponsored or endorsed by Disney, Lucasfilm or FFG.</footer>'),
        unsafe_allow_html=True,
    )


if st.session_state.pendiente:
    peticion = st.session_state.pendiente

    with st.chat_message("assistant", avatar=marca.GESTOS["duda"]):
        if peticion.get('tipo') == 'elegir_swu':
            st.markdown('**' + escapar_markdown(peticion['mensaje']) + '**')
            prefijo = f"swu_{st.session_state.thread_id}_{peticion['pos']}_"
            eleccion = None
            selector = st.empty()
            with selector.container():
                if any(o.get('imagenes') for o in peticion['opciones']):
                    eleccion = galeria(peticion['opciones'], prefijo + 'galeria', elegir=True)
                else:
                    for opcion in peticion['opciones']:
                        if st.button(opcion['etiqueta'], key=prefijo + opcion['codigo'], **ANCHO_COMPLETO):
                            eleccion = opcion['codigo']
                if st.button(tr('Ninguna de estas · Cancelar', 'None of these · Cancel'), key=prefijo + 'cancelar'):
                    eleccion = 'cancelar'
            if eleccion:
                try:
                    turno = uuid.uuid4().hex
                    if eleccion != 'cancelar':
                        # Sustituir todo el bloque de opciones por una única línea.
                        # Otro contenedor conservaría botones obsoletos hasta el rerun.
                        marca.progreso(selector, tr('Carta seleccionada','Selected card') + f' · {eleccion}', 'celebracion')
                        seguir_seleccion(data={'turno':turno}, key='progreso_swu')
                    reanudar(eleccion)
                    if eleccion != 'cancelar':
                        st.session_state.seguir_swu = (st.session_state.thread_id, turno)
                    st.rerun()
                except Exception:
                    st.error(tr('No he podido retomar la consulta. Vuelve a abrir la conversación.', 'Could not resume. Reopen this conversation.'))
        elif peticion.get('tipo') == 'aclarar_mesa':
            st.write(peticion['mensaje'])
            with st.form('aclarar_' + st.session_state.thread_id):
                dato = st.text_input(tr('Dato de la mesa','Board detail'), max_chars=350)
                continuar = st.form_submit_button(tr('Continuar','Continue'), type='primary')
                cancelar = st.form_submit_button(tr('Cancelar', 'Cancel'))
            if cancelar or (continuar and dato.strip()):
                reanudar('cancelar' if cancelar else dato.strip())
                st.rerun()
        else:
            st.warning(peticion.get("mensaje", tr('Se necesita una confirmación.', 'Confirmation required.')))

            col_si, col_no = st.columns(2)

            if col_si.button(tr('Sí, continuar', 'Yes, continue'), type="primary", **ANCHO_COMPLETO):
                try:
                    reanudar("s")
                    st.rerun()
                except Exception as error:
                    st.error(tr('No se pudo reanudar la conversación.', 'Unable to resume the conversation.'))

            if col_no.button(tr('No, cancelar', 'No, cancel'), **ANCHO_COMPLETO):
                try:
                    reanudar("n")
                    st.rerun()
                except Exception as error:
                    st.error(tr('No se pudo reanudar la conversación.', 'Unable to resume the conversation.'))

pie_legal()

seguimiento = st.session_state.pop('seguir_swu', None)
if seguimiento and seguimiento[0] == st.session_state.thread_id:
    seguir_seleccion(data={'turno':seguimiento[1]}, key='fin_respuesta_swu')
