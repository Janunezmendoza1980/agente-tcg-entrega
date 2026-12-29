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
from grafo import construir_grafo
from memoria import abrir_memoria
from observabilidad import invocar as invocar_con_traza
from historial_web import RepositorioWebPostgres, crear_adjunto, referencia_adjunto
from servicios import servicios_reales
from galeria_swu import formato_respuesta_swu, galeria, seguir_seleccion
from version_app import version
from latencia import avisar


# ------------------------------------------------------------
# CONFIGURACIÓN DE LA PÁGINA
# ------------------------------------------------------------

st.set_page_config(
    page_title="Asistente de reglas TCG",
    page_icon="🎴",
    layout="centered",
    initial_sidebar_state="expanded",
)

# Se ejecuta antes de abrir memoria, mostrar conversaciones o inicializar el grafo.
PROPIETARIO = proteger_interfaz(st)
if os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'oidc' and config.MEMORIA_BACKEND != 'postgres':
    st.error('El acceso autenticado requiere memoria PostgreSQL aislada por usuario.')
    st.stop()
if st.session_state.get('_propietario_autenticado') not in (None, PROPIETARIO):
    st.session_state.clear()
st.session_state['_propietario_autenticado'] = PROPIETARIO

st.markdown(
    """
<style>
/* Torneo profesional: superficies oscuras, contraste alto y acento violeta. */
[data-testid="stAppViewContainer"] { background: #0e1018; color: #f2f3fb; }
[data-testid="stHeader"] { background: rgba(14, 16, 24, .96); }
section[data-testid="stSidebar"] { background: #151722; border-right: 1px solid #303448; }
section[data-testid="stSidebar"] [data-testid="stSidebarContent"] { padding-top: 1.1rem; }
[data-testid="stMainBlockContainer"] { max-width: none; padding: 1rem 2.5rem 5rem; }
h1, h2, h3 { letter-spacing: -.035em; color: #f2f3fb; }
p, label, [data-testid="stCaptionContainer"] { color: #d3d5e2; }
section[data-testid="stSidebar"] h2 { font-size: 1.28rem; margin-bottom: .1rem; }
section[data-testid="stSidebar"] .tcg-sidebar-name { color: #f2f3fb; font-size: 1.24rem; font-weight: 750; letter-spacing: -.03em; margin-top: .2rem; }
section[data-testid="stSidebar"] .tcg-sidebar-subtitle { color: #9299ae; font-size: .68rem; font-weight: 700; letter-spacing: .12em; margin: .15rem 0 1.1rem; text-transform: uppercase; }
div[data-testid="stLayoutWrapper"]:has(> .st-key-cabecera_tcg) { position: sticky; top: 2.75rem; z-index: 20; background: #0e1018; padding: .25rem 0 .45rem; }
.st-key-cabecera_tcg [data-testid="stImage"] img { display: block; width: 100%; height: 110px; object-fit: cover; object-position: center 39%; border-radius: 10px; }
div[data-testid="stButton"] button { border-radius: 10px; transition: border-color .15s, background .15s; }
button[kind="primary"] { background: #7868ed; border-color: #7868ed; color: white; font-weight: 700; }
button[kind="primary"]:hover { background: #8b7cf4; border-color: #a99eff; color: white; }
[class*="st-key-sugerencia_"] button { border: 1px solid #383d52; background: #1b1e2b; color: #eef0fb; text-align: left; justify-content: flex-start; min-height: 3.2rem; }
[class*="st-key-sugerencia_"] button:hover { border-color: #9c8fff; color: white; }
[data-testid="stChatMessage"] { background: #1b1e2b; border: 1px solid #34394d; border-radius: 14px; padding: 1rem 1.2rem; box-shadow: 0 12px 35px #0002; }
[data-testid="stChatMessage"]:has(.tcg-message-user) { background: #242839; border-left: 3px solid #8e80ff; box-shadow: none; }
[data-testid="stChatMessage"] [data-testid^="stChatMessageAvatar"] { display: none; }
[data-testid="stChatMessage"] [data-testid="stChatMessageContent"] { width: 100%; }
[data-testid="stChatMessage"] .tcg-message-role { color: #aaa0ff; font-size: .68rem; font-weight: 750; letter-spacing: .12em; text-transform: uppercase; margin-bottom: .2rem; }
[data-testid="stChatMessage"] .tcg-message-user { color: #b6adff; }
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li { color: #f2f3fb; line-height: 1.7; }
[data-testid="stChatMessage"]:has(.tcg-message-assistant) strong { color: #b8aeff; font-weight: 750; }
[data-testid="stChatMessage"] a { color: #b6adff; }
[data-testid="stChatInput"] { border: 1px solid #444a62; border-radius: 14px; background: #1b1e2b; }
[data-testid="stExpander"] { border: 1px solid #34394d; border-radius: 10px; background: #202432; }
[data-testid="stImage"] img { border-radius: 14px; }
.tcg-kicker { color: #aaa0ff; font-size: .72rem; font-weight: 800; letter-spacing: .14em; text-transform: uppercase; margin: .55rem 0 .35rem; }
.tcg-subtitle { color: #bdc2d5; font-size: .96rem; line-height: 1.55; margin: -.25rem 0 1.3rem; }
.tcg-footnote { color: #9da4ba; font-size: .78rem; line-height: 1.5; margin-top: .5rem; }
.st-key-cabecera_tcg { position: relative; }
.st-key-cabecera_tcg [data-testid="stElementContainer"]:has(.tcg-hero-title) { position: absolute; inset: 0; width: 100%; height: 110px; pointer-events: none; }
.tcg-hero-title { width: 100%; height: 110px; display: flex; align-items: center; justify-content: center; border-radius: 10px; background: linear-gradient(90deg, #0d101544, #0d101570, #0d101544); color: #fff; font-size: clamp(1.25rem, 3vw, 2rem); font-weight: 800; letter-spacing: -.025em; text-shadow: 0 2px 12px #000; }
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button { border-radius: 9px; color: #c4c9dc; }
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button[kind="secondary"] { background: #242839; border: 1px solid #45415f; color: #f2f3fb; }
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button [data-testid="stIconMaterial"] { color: #a99eff; }
section[data-testid="stSidebar"] .tcg-sidebar-section { color: #9299ae; font-size: .68rem; font-weight: 750; letter-spacing: .12em; text-transform: uppercase; margin: 1.5rem .25rem .25rem; }
@media (max-width: 640px) {
    [data-testid="stMainBlockContainer"] { padding: .4rem 1rem 5rem; }
    .st-key-cabecera_tcg [data-testid="stImage"] img { height: 72px; }
    .st-key-cabecera_tcg [data-testid="stElementContainer"]:has(.tcg-hero-title), .tcg-hero-title { height: 72px; }
    [data-testid="stChatMessage"] { padding: .8rem; }
}
/* En pantallas estrechas Streamlit apila las columnas; en la barra lateral
   el título y la papelera deben seguir en la misma fila. */
section[data-testid="stSidebar"] [data-testid="stHorizontalBlock"] {
    flex-wrap: nowrap !important;
    align-items: center;
}
section[data-testid="stSidebar"] [data-testid="stColumn"] {
    min-width: 0 !important;
}
/* Lista de conversaciones: título alineado a la izquierda y en una línea. */
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button {
    justify-content: flex-start;
    text-align: left;
}
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button > div {
    min-width: 0;
    width: 100%;
}
section[data-testid="stSidebar"] [class*="st-key-abrir_"] button p {
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
    text-align: left;
}
/* Papelera discreta hasta que se pasa el ratón por encima. */
section[data-testid="stSidebar"] [class*="st-key-borrar_"] button {
    opacity: 0.45;
}
section[data-testid="stSidebar"] [class*="st-key-borrar_"] button:hover {
    opacity: 1;
}
/* Etiquetas de grupo (Hoy, Ayer...) */
section[data-testid="stSidebar"] .grupo-conversaciones {
    font-size: 0.72rem;
    font-weight: 600;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    opacity: 0.6;
    margin: 0.9rem 0 0.1rem 0.25rem;
}
</style>
""",
    unsafe_allow_html=True,
)

logging.basicConfig(level=logging.INFO)

imagen_universos = Path(__file__).parent / "assets" / "universos_tcg.png"
if imagen_universos.is_file():
    with st.container(key="cabecera_tcg"):
        st.image(str(imagen_universos), width="stretch", alt="Ilustración de universos de fantasía, ciencia ficción y cyberpunk")
        st.markdown('<div class="tcg-hero-title" role="heading" aria-level="1">Asistente TCG</div>', unsafe_allow_html=True)
if os.getenv('APP_DEMO', '0') == '1':
    st.caption('Historial privado · Soporte en asistentereglastcg@gmail.com')


try:
    ADMIN = panel_tcg.entrada(st, PROPIETARIO)
except (psycopg.Error, PoolTimeout):
    st.error("No se pudo verificar el acceso y los límites. Inténtalo más tarde.")
    st.stop()

# Compatibilidad entre versiones de Streamlit: `width="stretch"` sustituye a
# `use_container_width=True` en las versiones recientes.
if "width" in inspect.signature(st.button).parameters:
    ANCHO_COMPLETO = {"width": "stretch"}
else:  # pragma: no cover - versiones antiguas
    ANCHO_COMPLETO = {"use_container_width": True}

PARAMETROS_CHAT_INPUT = inspect.signature(st.chat_input).parameters

TITULO_BORRADOR = "Nueva conversación"
EXTENSIONES_IMAGEN = {".png", ".jpg", ".jpeg", ".webp"}
# El grafo solo admite WAV (ver multimodal.validar_audio).
EXTENSIONES_AUDIO = {".wav"} if ADMIN else set()

SUGERENCIAS = [
    "En Star Wars: Unlimited, ¿una unidad rescatada puede activar Emboscada?",
    "En Magic, ¿está prohibida Ancient Den en Modern?",
    "En Cyberpunk TCG, ¿cuántas veces puedo hacer mulligan?",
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
        raise PermissionError('La conversación no está disponible.')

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

    st.session_state.aviso = ("ok", "Conversación eliminada.")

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
        raise PermissionError('La conversación no está disponible.')
    # La interfaz solo recibe nombres de etapas. El trabajo no accede a Streamlit.
    cola = SimpleQueue()
    def ejecutar():
        token = avisar.set(cola.put)
        try:
            with ctl.ejecutar(autorizacion) as resumen:
                resultado = invocar_con_traza(grafo, entrada, cfg)
                resumen['juego'] = resultado.get('juego_actual')
                return resultado
        finally:
            avisar.reset(token)

    etiqueta = 'Retomando la consulta…' if isinstance(entrada, Command) else 'Procesando la consulta…'
    panel = st.empty()
    estado = panel.status(etiqueta, expanded=False)
    try:
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix='turno-tcg') as pool:
            tarea = pool.submit(copy_context().run, ejecutar)
            while not tarea.done():
                try:
                    paso = cola.get(timeout=0.08)
                except Empty:
                    continue
                if paso != etiqueta:
                    etiqueta = paso
                    estado.update(label=paso+'…')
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
        "content": resultado.get("respuesta") or "(sin respuesta)",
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
    guardar_historial(st.session_state.thread_id, mensajes, adjuntos=adjuntos)
    st.session_state.mensajes = mensajes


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
        titulo = "Consulta con imagen" if hay_imagenes else "Nota de voz"

    return titulo[:55] + "..." if len(titulo) > 55 else titulo


def preparar_turno(texto, imagenes, audio):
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

    guardar_historial(
        thread_id,
        mensajes,
        titulo=titulo_desde(texto, bool(rutas_imagenes), bool(ruta_audio)) if era_borrador else None,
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
        return "Anteriores"

    if dias <= 0:
        return "Hoy"
    if dias == 1:
        return "Ayer"
    if dias <= 7:
        return "Últimos 7 días"
    return "Anteriores"


def fila_conversacion(conversacion, activa):
    thread_id = conversacion["thread_id"]
    titulo = conversacion.get("titulo") or TITULO_BORRADOR

    if st.session_state.confirmar_borrado_id == thread_id:
        with st.container(border=True):
            st.markdown("**¿Eliminar esta conversación?**")
            st.caption(
                f"«{escapar_markdown(titulo)}». Se borrarán sus mensajes, "
                "imágenes, audios y memoria."
            )

            col_si, col_no = st.columns(2)
            col_si.button(
                "Eliminar", key=f"si_borrar_{thread_id}", type="primary",
                on_click=eliminar_y_navegar, args=(thread_id,), **ANCHO_COMPLETO,
            )
            col_no.button(
                "Cancelar", key=f"no_borrar_{thread_id}",
                on_click=cancelar_borrado, **ANCHO_COMPLETO,
            )
        return

    col_titulo, col_borrar = st.columns([6, 1], vertical_alignment="center", gap="small")

    col_titulo.button(
        escapar_markdown(titulo),
        icon=":material/chat_bubble_outline:",
        key=f"abrir_{thread_id}",
        type="secondary" if activa else "tertiary",
        help=titulo,
        on_click=abrir_conversacion,
        args=(thread_id,),
        **ANCHO_COMPLETO,
    )
    col_borrar.button(
        "🗑️", key=f"borrar_{thread_id}", type="tertiary",
        help="Eliminar conversación", on_click=pedir_borrado, args=(thread_id,),
    )


with st.sidebar:
    st.markdown('<div class="tcg-sidebar-name">Asistente TCG</div>'
                '<div class="tcg-sidebar-subtitle">Reglas · Cartas · Banlists</div>',
                unsafe_allow_html=True)

    st.button(
        "Nueva conversación",
        key="nueva_conversacion",
        type="primary",
        icon=":material/add:",
        on_click=nueva_conversacion,
        **ANCHO_COMPLETO,
    )

    st.markdown('<div class="tcg-sidebar-section">Conversaciones recientes</div>', unsafe_allow_html=True)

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
        st.caption("Todavía no hay conversaciones guardadas.")

    st.divider()

    with st.expander("Ajustes"):
        if ADMIN:
            st.toggle(
                "🔊 Responder también por voz",
                key="quiere_voz",
                help="Genera un audio de máximo 3 frases con la respuesta.",
            )
        st.caption(panel_tcg.AVISO)
        st.caption("Identificador del hilo")
        st.code(st.session_state.thread_id, language=None)
        st.caption("Cada conversación tiene su propia memoria.")
        st.caption(f"Versión de la aplicación · {version()}")

    if os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'oidc':
        if st.button("Cerrar sesión", key="cerrar_sesion", type="tertiary", icon=":material/logout:"):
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
    "Pregunta sobre reglas, cartas o banlists…  (📎 imágenes · 🎤 voz)" if ADMIN else "Pregunta sobre reglas, cartas o banlists…  (📎 imágenes)",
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
        st.toast("Resuelve primero la confirmación pendiente.", icon="⚠️")
    elif texto.strip() or imagenes or audio:
        from router_mixto import decidir_por_reglas
        try:
            if len(texto)>4000 or len(imagenes)>5 or any(f.size>config.MAX_IMAGEN_BYTES for f in imagenes):
                raise ctl.Limite("Máximo de 4.000 caracteres y 5 imágenes dentro del tamaño admitido.")
            estatica = not (audio or imagenes or ADMIN) and bool(
                (decidir_por_reglas(texto,['star_wars_unlimited']) or {}).get('solo_ficha'))
            autorizacion = ctl.iniciar(PROPIETARIO,len(imagenes),bool(audio),not estatica,estatica)
            entrada_grafo = preparar_turno(texto, imagenes, audio)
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

if conversacion_vacia:
    st.markdown('<div class="tcg-kicker">Centro de consultas</div>', unsafe_allow_html=True)
    st.markdown("# Tu pregunta, con fundamento.")
    st.markdown(
        '<p class="tcg-subtitle">Consulta reglas y banlists de tus juegos de cartas, '
        'con las fuentes a mano.</p>', unsafe_allow_html=True,
    )
else:
    st.subheader(titulo_actual, anchor=False)


# ------------------------------------------------------------
# PANTALLA DE BIENVENIDA
# ------------------------------------------------------------

if conversacion_vacia and not st.session_state.pendiente:
    st.markdown("##### Empieza con una pregunta")

    for i, sugerencia in enumerate(SUGERENCIAS):
        st.button(
            f"💬 {sugerencia}",
            key=f"sugerencia_{i}",
            on_click=usar_sugerencia,
            args=(sugerencia,),
            **ANCHO_COMPLETO,
        )

    st.markdown('<p class="tcg-footnote">Adjunta imágenes de cartas. '
                'La cobertura depende de los reglamentos disponibles.</p>', unsafe_allow_html=True)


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


def mostrar_mensaje(mensaje, indice):
    es_asistente = mensaje["role"] == "assistant"

    with st.chat_message(mensaje["role"]):

        clase = 'tcg-message-assistant' if es_asistente else 'tcg-message-user'
        etiqueta = 'Respuesta' if es_asistente else 'Tu pregunta'
        st.markdown(f'<div class="tcg-message-role {clase}">{etiqueta}</div>', unsafe_allow_html=True)

        cartas = mensaje.get("galeria_swu") if es_asistente else None
        contenido = mensaje.get("content") or ""
        if es_asistente:
            contenido = formato_respuesta_swu(contenido)
        if cartas:
            clave = f"figuras_{st.session_state.thread_id}_{indice}"
            if len(cartas) == 1:
                visual, texto = st.columns([1, 2])
                with visual:
                    galeria(cartas, clave)
                texto.markdown(contenido)
            else:
                galeria(cartas, clave)
                st.markdown(contenido)
        elif contenido:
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
            with st.expander(f"Aclaraciones de cartas ({len(notas)})"):
                for n in notas:
                    st.caption(f"{n['codigo']} · {n['idioma'].upper()}")
                    st.write(escapar_markdown(n['texto']))

        if mensaje.get("textos_imagenes"):
            with st.expander("Descripción de las imágenes"):
                for i, texto in enumerate(mensaje["textos_imagenes"], start=1):
                    st.markdown(f"**Imagen {i}**")
                    st.write(texto)

        if mensaje.get("texto_audio"):
            with st.expander("Transcripción del audio"):
                st.write(mensaje["texto_audio"])

        fuentes = mensaje.get("fuentes") or []

        if fuentes:
            with st.expander(f"Fuentes consultadas ({len(fuentes)})"):
                for fuente in fuentes:
                    if "documento" in fuente:
                        st.write(
                            f"📄 {fuente['documento']} "
                            + (f"· § {fuente['referencia']} · pág. {fuente['paginas']}"
                               if fuente.get('referencia') else f"(pág. {fuente['paginas']}, chunk {fuente['chunk']})")
                        )
                    else:
                        titulo = fuente.get("titulo") or "Fuente"
                        url = fuente.get("url")

                        if url:
                            st.markdown(f"- [{titulo}]({url})")
                        else:
                            st.write(titulo)

        if mensaje.get("ruta_resultado"):
            st.info(f"Informe guardado en: {mensaje['ruta_resultado']}")

        if mensaje.get("resumen_voz"):
            st.caption(mensaje["resumen_voz"])

        audio_salida = contenido_adjunto(mensaje.get("ruta_audio_salida")) if ADMIN else None
        if ADMIN and audio_salida is not None:
            mostrar_adjunto_privado(audio_salida, 'audio')


for indice, mensaje in enumerate(st.session_state.mensajes):
    mostrar_mensaje(mensaje, indice)


# ------------------------------------------------------------
# TURNO EN CURSO: la pregunta ya se ve; la respuesta llega después
# ------------------------------------------------------------

if entrada_grafo is not None:
    cfg = {"configurable": {"thread_id": st.session_state.thread_id}}

    with st.chat_message("assistant"):
        st.markdown('<div class="tcg-message-role tcg-message-assistant">Respuesta</div>', unsafe_allow_html=True)
        with st.container():
            try:
                procesar_resultado(invocar(entrada_grafo, cfg, autorizacion))

            except Exception as error:
                if isinstance(error, (psycopg.OperationalError, psycopg.InterfaceError,
                                      psycopg2.OperationalError, psycopg2.InterfaceError,
                                      PoolTimeout)):
                    mensaje_error = ('Se ha interrumpido la conexión con la base de datos. '
                                     'Espera unos segundos e inténtalo de nuevo.')
                else:
                    mensaje_error = str(error) if isinstance(error, ctl.Limite) else "No se pudo completar la consulta."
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
        '<footer class="tcg-footnote" style="border-top:1px solid #34394d;padding:1rem 0 .4rem;'
        'margin-top:2rem;text-align:center;line-height:1.55">'
        'Star Wars © &amp; ™ Lucasfilm Ltd. (Disney). Star Wars™: Unlimited es un juego de '
        'Fantasy Flight Games (FFG). Las imágenes, ilustraciones y marcas pertenecen a '
        'sus respectivos titulares. Este asistente es independiente y no está afiliado, '
        'patrocinado ni avalado por Disney, Lucasfilm o FFG.</footer>',
        unsafe_allow_html=True,
    )


if st.session_state.pendiente:
    peticion = st.session_state.pendiente

    with st.chat_message("assistant"):
        st.markdown('<div class="tcg-message-role tcg-message-assistant">Respuesta</div>', unsafe_allow_html=True)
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
                if st.button('Ninguna de estas · Cancelar', key=prefijo + 'cancelar'):
                    eleccion = 'cancelar'
            if eleccion:
                try:
                    turno = uuid.uuid4().hex
                    if eleccion != 'cancelar':
                        # Sustituir todo el bloque de opciones por una única línea.
                        # Otro contenedor conservaría botones obsoletos hasta el rerun.
                        selector.caption(f'Carta seleccionada · {eleccion}')
                        seguir_seleccion(data={'turno':turno}, key='progreso_swu')
                    reanudar(eleccion)
                    if eleccion != 'cancelar':
                        st.session_state.seguir_swu = (st.session_state.thread_id, turno)
                    st.rerun()
                except Exception:
                    st.error('No he podido retomar la consulta. Vuelve a abrir la conversación.')
        elif peticion.get('tipo') == 'aclarar_mesa':
            st.write(peticion['mensaje'])
            with st.form('aclarar_' + st.session_state.thread_id):
                dato = st.text_input('Dato de la mesa', max_chars=350)
                continuar = st.form_submit_button('Continuar', type='primary')
                cancelar = st.form_submit_button('Cancelar')
            if cancelar or (continuar and dato.strip()):
                reanudar('cancelar' if cancelar else dato.strip())
                st.rerun()
        else:
            st.warning(peticion.get("mensaje", "Se necesita una confirmación."))

            col_si, col_no = st.columns(2)

            if col_si.button("Sí, continuar", type="primary", **ANCHO_COMPLETO):
                try:
                    with st.spinner("Procesando la investigación…"):
                        reanudar("s")
                    st.rerun()
                except Exception as error:
                    st.error(f"Error al reanudar el grafo: {error}")

            if col_no.button("No, cancelar", **ANCHO_COMPLETO):
                try:
                    reanudar("n")
                    st.rerun()
                except Exception as error:
                    st.error(f"Error al reanudar el grafo: {error}")

pie_legal()

seguimiento = st.session_state.pop('seguir_swu', None)
if seguimiento and seguimiento[0] == st.session_state.thread_id:
    seguir_seleccion(data={'turno':seguimiento[1]}, key='fin_respuesta_swu')
