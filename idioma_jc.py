"""Idioma de interfaz por contexto de ejecución, nunca global por proceso."""
from contextvars import ContextVar

idioma = ContextVar('idioma_jc', default='es')


def tr(es, en):
    return en if idioma.get() == 'en' else es


def instrucciones(texto):
    return tr(texto, texto.replace('en español', 'en inglés') +
              '\nAnswer in US English. Use official English card and keyword names.')


def selector(st):
    actual = st.session_state.get('lengua_jc', 'es')
    idioma.set(actual)
    def cambiar():
        st.session_state.lengua_jc = 'es' if actual == 'en' else 'en'
        st.query_params['lang'] = st.session_state.lengua_jc
    st.button(tr('EN', 'ES'), key=tr('idioma_us', 'idioma_es'), on_click=cambiar,
              help=tr('English (US)', 'Español'), type='tertiary')


PASOS = {
    "Identificando las imágenes": "Identifying images",
    "Transcribiendo el audio": "Transcribing audio",
    "Identificando la consulta": "Understanding your question",
    "Preparando la respuesta": "Preparing an answer",
    "Verificando la respuesta": "Checking the answer",
    "Consultando la lista de restricciones": "Checking card legality",
    "Preparando el audio": "Preparing audio",
    "Revisando la respuesta": "Reviewing the answer",
    "Consultando las normas de juego organizado": "Checking tournament rules",
    "Consultando el reglamento": "Checking the rules",
    "Buscando reglas y excepciones adicionales": "Looking for additional rules and exceptions",
    "Consultando el inventario de cartas": "Searching the card catalog",
    "Recuperando las fichas seleccionadas": "Retrieving selected cards",
    "Procesando la consulta": "Processing your question",
    "Retomando la consulta": "Resuming your question"
}


def paso(texto):
    return tr(texto, PASOS.get(texto.rstrip('…'), texto.rstrip('…')) + ('…' if texto.endswith('…') else ''))
