"""Galería de SWU. El navegador solicita las imágenes al CDN sin reenviar la URL del hilo."""
from pathlib import Path
import re
import streamlit as st

ASSETS = Path(__file__).resolve().parent / 'assets'
_CITAS = re.compile(
    r'\((SWH_Comp_Rules_v[\d_]+), pág\. (\d+(?:-\d+)?(?: · \1, pág\. \d+(?:-\d+)?)*)\)$')


def formato_respuesta_swu(contenido):
    """Conserva las páginas y destaca la conclusión solo al representar el chat."""
    parrafos = contenido.split('\n\n')
    if not any(_CITAS.search(p) for p in parrafos):
        return contenido
    for i, parrafo in enumerate(parrafos):
        m = _CITAS.search(parrafo)
        texto = parrafo[:m.start()].rstrip() if m else parrafo
        if i == 0 and texto and '**' not in texto:
            texto = f'**{texto}**'
        if m:
            paginas = m[2].split(f' · {m[1]}, pág. ')
            etiqueta = 'págs.' if len(paginas) > 1 or '-' in m[2] else 'pág.'
            from idioma_jc import tr
            etiqueta = tr(etiqueta, 'p.' if etiqueta=='pág.' else 'pp.')
            texto += f" ({m[1]}, {etiqueta} {', '.join(paginas)})"
        parrafos[i] = texto
    return '\n\n'.join(parrafos)


seguir_seleccion = st.components.v2.component(
    'seguir_seleccion_swu',
    html='<span class="fin-swu" aria-hidden="true"></span>',
    js=(ASSETS / 'seguir_swu.js').read_text(encoding='utf-8'),
)


_galeria = st.components.v2.component(
    'galeria_cartas_swu',
    html='<section class="coleccion" aria-label="Cartas de Star Wars Unlimited"></section>',
    js=(ASSETS / 'galeria_swu.js').read_text(encoding='utf-8'),
    css=(ASSETS / 'galeria_swu.css').read_text(encoding='utf-8'),
)


def correcciones(ficha):
    zonas = {'accion_epica': 'Acción épica', 'rasgos': 'Rasgos', 'nombre': 'Nombre',
             'anverso': 'Anverso', 'reverso': 'Reverso', 'terminologia': 'Terminología',
             'despliegue': 'Despliegue'}
    from idioma_jc import tr
    zonas = tr(zonas, dict(zip(zonas, ['Epic action','Traits','Name','Front','Back','Terminology','Deploy'])))
    filas = []

    def agregar(zona, texto, idioma, prefijo=''):
        texto = re.sub(r'^\s*\(errata\)\s*', '', texto or '', flags=re.I).strip()
        rotulo = prefijo + zonas.get(zona, 'Carta') + (' · EN' if idioma == 'en' else '')
        if texto and (rotulo, texto) not in filas:
            filas.append((rotulo, texto))

    for nota in ficha.get('notas', []):
        if nota.get('categoria') == 'errata':
            agregar(nota.get('zona'), nota.get('texto'), nota.get('idioma'))
    for zona, dato in ficha.get('textos', {}).items():
        if dato.get('corregido'):
            agregar(zona, dato.get('texto'), dato.get('idioma'), tr('Texto vigente · ', 'Current text · '))
    for idioma in ('es', 'en'):
        nombre = ficha.get('titulos', {}).get(idioma + '_corregido')
        if nombre:
            agregar('nombre', nombre[0], idioma, tr('Texto vigente · ', 'Current text · '))
    return filas


@st.cache_data(ttl=900, show_spinner=False)
def indice_erratas(idioma='es'):
    # Solo datos públicos del catálogo. Nunca se almacenan mensajes en esta caché.
    from cartas_swu_db import fichas_con_errata
    return {f['codigo_ref']: correcciones(f) for f in fichas_con_errata(idioma)}


def galeria(cartas, clave, elegir=False, *, enlaces=False):
    eventos = {'on_eleccion_change': lambda: None} if elegir else {}
    try:
        from idioma_jc import idioma
        indice = {} if enlaces else indice_erratas(idioma.get())
        cartas = [dict(c, erratas=indice.get(c['codigo'], [])) for c in cartas]
    except RuntimeError:
        from idioma_jc import tr
        st.caption(tr('No se pudieron comprobar las erratas del catálogo.', 'Could not check catalog errata.'))
    resultado = _galeria(data={'cartas': cartas, 'elegir': elegir, 'enlaces': enlaces, 'idioma': idioma.get()}, key=clave, **eventos)
    if elegir and resultado.eleccion in {c['codigo'] for c in cartas}:
        return resultado.eleccion
    return None
