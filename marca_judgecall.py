"""Elementos de identidad compartidos por el acceso, la administración y el chat."""
from base64 import b64encode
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
        <div class="jc-velocidad" role="img" aria-label="{LEMA}"
             style="--jc-art:url(data:image/png;base64,{BANNER})">
          <div class="jc-art"><i></i><b></b><em></em><span></span></div>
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
    perfil = 'Administrador' if admin else 'Mi cuenta'
    st.markdown(f'<div class="jc-perfil"><span>{escape(iniciales)}</span>'
                f'<div>{escape(alias)}<small>{perfil}</small></div></div>', unsafe_allow_html=True)


def titulo(st, texto, mensajes):
    juego = next((m.get('juego') for m in reversed(mensajes) if m.get('juego')),None)
    etiqueta = {'star_wars_unlimited':'Star Wars: Unlimited', 'magic':'Magic: The Gathering',
                'cyberpunk':'Cyberpunk TCG'}.get(juego)
    tag = f'<span>{etiqueta}</span>' if etiqueta else ''
    st.markdown(f'<div class="jc-titulo"><strong>{escape(texto)}</strong>{tag}</div>',
                unsafe_allow_html=True)
