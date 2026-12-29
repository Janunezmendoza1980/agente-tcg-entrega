"""Acceso OIDC local y federado."""
import hmac
import hashlib
import os
from urllib.parse import urlparse, urlencode


def url_salida_cognito(endpoint, client_id, redirect_uri):
    """Cognito requiere logout_uri en lugar de post_logout_redirect_uri."""
    destino = urlparse(redirect_uri)
    if destino.scheme != 'https' or not destino.netloc:
        raise ValueError('URL de retorno no valida.')
    inicio = destino._replace(path='/', params='', query='', fragment='').geturl()
    return endpoint + '?' + urlencode({'client_id': client_id, 'logout_uri': inicio})


def adaptar_cierre_cognito():
    """Adapta la URL de salida que construye Streamlit 1.68 para Cognito."""
    import streamlit.web.server.starlette.starlette_auth_routes as rutas
    original = rutas.build_logout_url
    if getattr(original, '_adaptada_cognito', False):
        return

    def construir(end_session_endpoint, client_id, post_logout_redirect_uri, id_token=None):
        endpoint = urlparse(end_session_endpoint)
        if endpoint.scheme == 'https' and (endpoint.hostname or '').endswith('.amazoncognito.com'):
            return url_salida_cognito(end_session_endpoint, client_id, post_logout_redirect_uri)
        return original(end_session_endpoint, client_id, post_logout_redirect_uri, id_token)

    construir._adaptada_cognito = True
    rutas.build_logout_url = construir


def autorizar_identidad(usuario, emisor, sujeto):
    """Exige identidad OIDC y una pareja emisor/sujeto configurada explícitamente."""
    if not emisor or not sujeto:
        return False
    iss = usuario.get('iss') or ''
    sub = usuario.get('sub') or ''
    return (usuario.get('is_logged_in') is True and isinstance(iss, str)
            and isinstance(sub, str) and hmac.compare_digest(iss, emisor)
            and hmac.compare_digest(sub, sujeto))


def clave_propietario(emisor, sujeto):
    """Identificador estable de la identidad OIDC, sin usar correo modificable."""
    if not isinstance(emisor, str) or not emisor or not isinstance(sujeto, str) or not sujeto:
        raise ValueError('Identidad incompleta.')
    return hashlib.sha256((emisor + '\0' + sujeto).encode('utf-8')).hexdigest()


def propietario_heredado():
    """Solo el propietario original puede recibir conversaciones sin dueño."""
    if os.getenv('APP_AUTH_MODE', 'local').strip().lower() == 'local':
        return 'local'
    return clave_propietario(os.getenv('APP_OIDC_ISSUER', '').strip(),
                             os.getenv('APP_OIDC_SUBJECT', '').strip())


def google(usuario, emisor):
    sub = usuario.get('sub')
    if not autorizar_identidad(usuario, emisor, sub):
        return False
    identidades = usuario.get('identities')
    nombre = usuario.get('cognito:username')
    return (isinstance(identidades, list) and isinstance(nombre, str)
            and any(isinstance(i, dict) and i.get('providerName') == 'Google'
                    and i.get('providerType') == 'Google' and i.get('userId')
                    and nombre.lower() == 'google_' + str(i['userId']).lower()
                    for i in identidades))


def proteger_interfaz(st):
    modo = os.getenv('APP_AUTH_MODE', 'local').strip().lower()
    if modo == 'local':
        return 'local'
    if modo != 'oidc':
        st.error('Configuración de acceso no válida.')
        st.stop()
    if '.amazonaws.com/' in os.getenv('APP_OIDC_ISSUER', ''):
        adaptar_cierre_cognito()
    emisor = os.getenv('APP_OIDC_ISSUER', '').strip()
    sujeto = os.getenv('APP_OIDC_SUBJECT', '').strip()
    if not emisor or not sujeto:
        st.error('Falta configurar la identidad autorizada de la aplicación.')
        st.stop()
    if not st.user.is_logged_in:
        st.title('Asistente TCG')
        st.write('Consulta reglas, cartas y eventos. Elige tu método de acceso en la siguiente pantalla.')
        st.caption('Guardamos el historial privado y los datos de uso para aplicar las cuotas. Evita compartir información personal. Soporte en asistentereglastcg@gmail.com.')
        if st.button('Iniciar sesión'):
            st.login()
        st.stop()
    sujetos = [sujeto] + [x.strip() for x in os.getenv('APP_OIDC_SUBJECTS', '').split(',') if x.strip()]
    if not any(autorizar_identidad(st.user, emisor, permitido) for permitido in sujetos) and not google(st.user, emisor):
        st.error('Esta cuenta no tiene acceso a la aplicación.')
        if st.button('Cerrar sesión'):
            st.logout()
        st.stop()
    return clave_propietario(st.user.get('iss'), st.user.get('sub'))
