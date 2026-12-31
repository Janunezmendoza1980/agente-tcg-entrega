"""Acceso OIDC local y federado."""
from idioma_jc import tr, selector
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
        if endpoint.scheme == 'https' and (
            (endpoint.hostname or '').endswith('.amazoncognito.com')
            or endpoint.netloc == 'auth.judgecall.app'
        ):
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


def privacidad(st):
    st.title(tr('Privacidad · JudgeCall', 'Privacy · JudgeCall'))
    st.write(tr('JudgeCall es un proyecto independiente de Jose Antonio Núñez Mendoza. Resuelve dudas sobre reglamentos, cartas y eventos. Contacto y solicitudes de datos en asistentereglastcg@gmail.com.', 'JudgeCall is an independent project by Jose Antonio Núñez Mendoza for questions about cards, rules and events. Contact and data requests: asistentereglastcg@gmail.com.'))
    st.subheader(tr('Acceso con Google', 'Sign in with Google'))
    st.write(tr('Google comunica datos básicos de identidad, perfil y correo a Amazon Cognito. Usamos un identificador de cuenta para aislar tus conversaciones y el correo o alias para gestionar acceso, soporte y cuotas. No pedimos acceso a mensajes de Gmail, contactos ni archivos. No vendemos tus datos ni los usamos para publicidad.', 'Google shares basic identity, profile and email information with Amazon Cognito. An account ID isolates conversations. Email or alias is used for access, support and quotas. We do not request Gmail messages, contacts or files, sell your data or use it for advertising.'))
    st.subheader(tr('Qué guardamos y con quién lo compartimos', 'Storage and sharing'))
    st.write(tr('AWS aloja la aplicación y gestiona la sesión mediante cookies. En Neon guardamos el perfil, mensajes, adjuntos, memoria y datos de consumo. Solo el administrador tiene audio. El panel de administración muestra cuentas, permisos y estadísticas de uso. Las consultas que requieren IA envían el contenido necesario a Google Vertex AI. Las ilustraciones del catálogo pueden solicitarse a un CDN externo. Las trazas de Langfuse están deshabilitadas para usuarios y colaboradores.', 'AWS hosts the app and manages sessions with cookies. Neon stores your profile, messages, attachments, memory and usage. Only admins have audio. Admins see accounts, permissions and usage statistics. AI questions send necessary content to Google Vertex AI. Card art may load from an external CDN. Langfuse tracing is disabled for users and collaborators.'))
    st.subheader(tr('Conservación y control', 'Retention and control'))
    st.write(tr('El historial se conserva hasta que lo borres con la papelera o solicites la baja. Borrar un hilo elimina mensajes, adjuntos y memoria de ese hilo de la base activa. Los registros de actividad y cuotas se guardan por separado hasta su depuración. Pueden quedar copias de seguridad durante la retención del proveedor. Para acceder, rectificar o solicitar el borrado de tus datos escribe desde el correo registrado. Revocar la conexión de Google no borra el historial almacenado.', 'History is retained until you delete it or request account closure. Deleting a thread removes its messages, attachments and memory from the active database. Activity and quota records are retained separately until cleanup. Provider backups may persist. Email us from your registered address to access, correct or delete your data. Revoking Google access does not delete history.'))
    st.markdown(tr('[Gestionar conexiones de Google](https://myaccount.google.com/connections) · [Volver al asistente](/)', '[Manage Google connections](https://myaccount.google.com/connections) · [Back to JudgeCall](/?lang=en)'))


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
    if getattr(st,'query_params',{}).get('privacidad') == '1':
        privacidad(st)
        st.stop()
    if not st.user.is_logged_in:
        from marca_judgecall import cabecera
        cabecera(st)
        with st.container(key='acceso_jc'):
            inicio(st)
        st.stop()
    sujetos = [sujeto] + [x.strip() for x in os.getenv('APP_OIDC_SUBJECTS', '').split(',') if x.strip()]
    if not any(autorizar_identidad(st.user, emisor, permitido) for permitido in sujetos) and not google(st.user, emisor):
        st.error(tr('Esta cuenta no tiene acceso a la aplicación.', 'This account does not have access.'))
        if st.button(tr('Cerrar sesión', 'Sign out')):
            st.logout()
        st.stop()
    return clave_propietario(st.user.get('iss'), st.user.get('sub'))


def inicio(st):
    selector(st)
    from marca_judgecall import mascota
    st.markdown('<div class="jc-saludo">' + mascota('parpadeo') + '</div>', unsafe_allow_html=True)
    st.title(tr('Inicia sesión', 'Sign in'))
    st.write(tr('Resuelve dudas sobre cartas, reglas y torneos de Star Wars: Unlimited. Retoma tus conversaciones desde cualquier dispositivo.', 'Ask about cards, rules and Star Wars: Unlimited tournaments. Resume your chats on any device.'))
    if 'google' in st.secrets['auth']:
        if st.button(tr('Continuar con Google', 'Continue with Google'), type='primary', width='stretch'):
            st.login('google')
    if st.button(tr('Acceder con usuario y contraseña', 'Sign in with username and password'), width='stretch'):
        st.login()
    st.caption(tr('Usamos tu identidad y correo para proteger el historial y gestionar las cuotas. Si ya tienes cuenta, usa el mismo método de acceso para recuperar tus conversaciones.', 'We use your identity and email to protect your history and manage quotas. Use the same sign-in method to keep your history.'))
    st.markdown(tr('[Política de privacidad](/?privacidad=1) · [Soporte](mailto:asistentereglastcg@gmail.com)', '[Privacy policy](/?privacidad=1&lang=en) · [Support](mailto:asistentereglastcg@gmail.com)'))
