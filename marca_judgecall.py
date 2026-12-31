"""Elementos de identidad compartidos por el acceso, la administración y el chat."""
from base64 import b64encode
from idioma_jc import tr, paso
from html import escape
from pathlib import Path

ASSETS = Path(__file__).resolve().parent / 'assets'
ICONO = str(ASSETS / 'judgecall-icono.png')
BANNER = b64encode((ASSETS / 'judgecall-banner.png').read_bytes()).decode('ascii')
LEMA = 'JudgeCall · Tus dudas sobre TCGs, carta por carta.'
BUHO = b64encode((ASSETS / 'judgecall-buho.png').read_bytes()).decode('ascii')
ESTILO = (ASSETS / 'judgecall.css').read_text(encoding='utf8')


def cabecera(st):
    with st.container(key='cabecera_tcg'):
        # Una sola ilustración para las tres capas.
        st.html(f"""
        <div class="jc-velocidad" role="img" aria-label="{tr(LEMA, 'JudgeCall · Your TCG questions, answered card by card.')}"
             style="--jc-art:url(data:image/png;base64,{BANNER})">
          <div class="jc-art"><i></i><b></b><em></em>{tr('', '<strong>Your TCG questions, answered card by card.</strong>')}<span></span></div>
        </div>
        """)


def lateral(st):
    st.sidebar.markdown(
        f'<div class="jc-logo"><img src="data:image/png;base64,{BUHO}" alt="">'
        '<span>Judge<b>Call</b></span></div>', unsafe_allow_html=True)


def cuenta(st, admin):
    nombre = st.user.get('name') or st.user.get('email') or st.user.get('cognito:username') or 'Cuenta'
    alias = str(nombre).split('@')[0]
    iniciales = ''.join(p[0] for p in alias.split()[:2]).upper()
    perfil = tr('Administrador','Administrator') if admin else tr('Mi cuenta','My account')
    st.markdown(f'<div class="jc-perfil"><span>{escape(iniciales)}</span>'
                f'<div>{escape(alias)}<small>{perfil}</small></div></div>', unsafe_allow_html=True)


def titulo(st, texto, mensajes):
    juego = next((m.get('juego') for m in reversed(mensajes) if m.get('juego')),None)
    etiqueta = {'star_wars_unlimited':'Star Wars: Unlimited', 'magic':'Magic: The Gathering',
                'cyberpunk':'Cyberpunk TCG'}.get(juego)
    tag = f'<span>{etiqueta}</span>' if etiqueta else ''
    st.markdown(f'<div class="jc-titulo"><strong>{escape(texto)}</strong>{tag}</div>',
                unsafe_allow_html=True)


# El navegador anima el SVG aislado y respeta prefers-reduced-motion.
GESTOS = {p.stem: 'data:image/svg+xml;base64,' + b64encode(p.read_bytes()).decode('ascii')
          for p in (ASSETS / 'jc').glob('*.svg')}


def mascota(gesto):
    return f'<img class="jc-mascota" alt="" src="{GESTOS[gesto]}">'


def gesto_paso(paso):
    texto = paso.casefold()
    if any(x in texto for x in ('reglamento', 'reglas', 'normas', 'preparando', 'revisando')):
        return 'lectura'
    if any(x in texto for x in ('inventario', 'imágenes', 'fichas', 'restricciones', 'verificando')):
        return 'lupa'
    return 'duda'


def progreso(panel, texto, gesto=None):
    panel.html('<div class="jc-paso" role="status" aria-live="polite">'
               + mascota(gesto or gesto_paso(texto)) + f'<span>{escape(paso(texto))}</span></div>')


def avatar(texto, reciente):
    inicio = (texto or '').lstrip('* ').casefold()
    duda = inicio.startswith(('no he podido', 'no se ha podido', 'no puedo', 'ahora no puedo',
                              'no se pudo', 'necesito', 'se ha interrumpido', '¿', 'no tengo'))
    return GESTOS[('duda' if duda else 'silbato') + ('' if reciente else '-fijo')]
