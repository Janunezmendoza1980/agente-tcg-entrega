"""Páginas públicas sin sesión, datos privados, JavaScript ni llamadas al modelo."""
from base64 import b64encode
from pathlib import Path
from starlette.requests import Request
from starlette.responses import FileResponse, JSONResponse, Response, HTMLResponse, RedirectResponse

ICON = 'data:image/png;base64,' + b64encode((Path(__file__).parent/'assets/judgecall-icono.png').read_bytes()).decode()
INSTALL = """<link rel="apple-touch-icon" sizes="180x180" href="/apple-touch-icon.png">
<link rel="manifest" href="/manifest.webmanifest">
<meta name="apple-mobile-web-app-title" content="JudgeCall">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="theme-color" content="#060a21">"""
ICONS = {'/apple-touch-icon.png':180, '/apple-touch-icon-precomposed.png':180,
         '/jc-192.png':192, '/jc-512.png':512}


def instalar_cabecera():
    """Añadir los metadatos al HTML de Streamlit al construir el contenedor."""
    import streamlit
    path = Path(streamlit.__file__).parent / 'static/index.html'
    html = path.read_text('utf8')
    if INSTALL not in html:
        if '</head>' not in html:
            raise RuntimeError('No se encuentra la cabecera de Streamlit')
        path.write_text(html.replace('</head>', INSTALL + '</head>', 1), 'utf8')


MAIL = 'asistentereglastcg@gmail.com'
STYLE = """
*{box-sizing:border-box}body{margin:0;color:#fffbef;background:#060a21;font:17px/1.6 system-ui,sans-serif}
main{width:min(92%,860px);margin:auto;padding:28px 0 42px}
header,footer{display:flex;align-items:center;gap:18px;flex-wrap:wrap}
header{border-bottom:1px solid #293454;padding-bottom:18px}header a:last-child{margin-left:auto}
a{color:#61e5ff;text-underline-offset:4px}header a:first-child{color:#fff3df;font-size:26px;font-weight:900;text-decoration:none}
img{vertical-align:middle;border-radius:12px;margin-right:10px}b,h2{color:#ff752d}
h1{font-size:clamp(34px,6vw,58px);letter-spacing:-.04em;line-height:1.12;margin:38px 0 14px}
h2{font-size:21px;margin:26px 0 5px}p{margin:6px 0 15px;color:#dbe3fa}
section{padding:10px 24px;background:#111939;border-left:4px solid #ff681b;border-radius:12px;margin:24px 0}
section h2{margin-top:8px}footer{border-top:1px solid #293454;padding-top:20px;margin-top:30px;font-size:14px}
.cta{display:inline-block;background:#ff742b;color:#060a21;border-radius:10px;font-weight:750;padding:11px 22px;text-decoration:none;margin:8px 14px 10px 0}
.cta:hover{background:#ff985c}a:focus-visible{outline:3px solid #fff;outline-offset:4px}
"""
HOME = {
'es': """<h1>Tus dudas sobre TCGs, carta por carta.</h1>
<p>JudgeCall es un asistente de reglas para juegos de cartas coleccionables. Pregunta por una interacción entre cartas, comprueba restricciones de formato o consulta un reglamento. Puedes revisar las fuentes que acompañan a la respuesta.</p>
<section><h2>¿Qué puedes preguntar?</h2>
<p>«¿Cuántas cartas robo al empezar en Star Wars: Unlimited?»<br>«¿Es legal Ancient Den en Modern de Magic?»<br>«¿Cómo funciona Emboscada al rescatar una unidad?»</p></section>
<p>En Star Wars: Unlimited basta con parte del nombre de la carta o su código. También puedes adjuntar una foto. Las consultas sobre normas de torneo solo están disponibles para este juego.</p>
<p>Usamos tu cuenta para guardar tus conversaciones, separar tu historial del de otras personas y gestionar los límites de uso. La IA puede equivocarse. Para una decisión oficial, consulta al juez del evento.</p>""",
'en': """<h1>Your TCG questions, answered card by card.</h1>
<p>JudgeCall is a trading card game rules assistant. Ask about card interactions, format restrictions or game rules and check the sources provided with the answer.</p>
<section><h2>What can you ask?</h2><p>“How many cards do I draw for my opening hand in Star Wars: Unlimited?”<br>“Is Ancient Den legal in Modern in Magic?”<br>“Can a rescued unit trigger Ambush?”</p></section>
<p>For Star Wars: Unlimited, enter part of a card name or its code. Photos are optional. Tournament rules are available only for this game.</p>
<p>Your account keeps your history separate, saves conversations and lets us manage usage limits. AI can make mistakes. Ask the event judge for official rulings.</p>"""}
POLICY = {
'es': [
('Quién gestiona JudgeCall','Jose Antonio Núñez Mendoza gestiona este asistente independiente de reglas de juegos de cartas. Para consultas de privacidad o solicitudes sobre tus datos, escribe a {contact}.'),
('Datos que recibimos de Google','Al elegir Continuar con Google, Google comparte con Amazon Cognito tu identificador de cuenta, correo electrónico, estado de verificación del correo y datos básicos de perfil como el nombre. JudgeCall utiliza la identidad de Cognito para autenticarte y separar tus datos. Guarda un identificador derivado de esa identidad y tu correo o alias para reconocer tu cuenta, gestionar permisos, cuotas y soporte. No solicitamos acceso a Gmail, contactos ni archivos de Google Drive.'),
('Conversaciones y actividad','Guardamos títulos, preguntas, respuestas, imágenes que adjuntas, memoria del chat y, para el administrador, audio y transcripciones. Registramos el consentimiento, perfil, fechas, juego, número de consultas e imágenes, tiempos, tokens y costes para prestar el servicio, controlar el presupuesto y evitar abusos. No incluyas datos personales innecesarios en las consultas.'),
('Proveedores y acceso','AWS aloja la aplicación y Cognito gestiona el acceso. Neon aloja la base PostgreSQL. Google Vertex AI procesa el contenido necesario para interpretar consultas, generar títulos y respuestas y verificarlas. La aplicación no incorpora el correo ni el perfil de Google a las preguntas enviadas al modelo. Al descargar ilustraciones, el servidor de imágenes puede recibir tu IP. El administrador gestiona cuentas y estadísticas de uso. Langfuse puede registrar consultas del administrador y está desactivado para usuarios y colaboradores.'),
('Protección y uso de los datos','Usamos HTTPS, cookies de sesión y controles de acceso por identidad. Limitamos el acceso a la operación y soporte del servicio. No vendemos datos de Google, no los usamos para publicidad ni para entrenar modelos de IA.'),
('Conservación y eliminación','Conservamos la cuenta mientras esté activa y el historial hasta que lo elimines o solicites la baja. La papelera borra los mensajes, adjuntos y memoria del hilo de la base activa. Los registros de uso y cuotas se guardan por separado hasta su depuración, sin un plazo automático fijo. Pueden persistir copias durante el ciclo de respaldo del proveedor.'),
('Tus opciones','Para acceder, corregir o solicitar la eliminación de tu cuenta y datos, escribe desde el correo registrado a {contact}. Puedes retirar la autorización desde {google}. Desconectar Google impide nuevos accesos por esa conexión, pero no elimina por sí solo el historial almacenado.')],
'en': [
('Who runs JudgeCall','Jose Antonio Núñez Mendoza runs this independent card game rules assistant. Contact {contact} about privacy or your data.'),
('Google account data','When you choose Continue with Google, Google shares your account identifier, email, email verification status and basic profile information such as your name with Amazon Cognito. JudgeCall uses Cognito identity to authenticate you and isolate your history. We store a derived identifier and your email or alias to manage access, usage limits and support. We do not request Gmail messages, contacts or Google Drive files.'),
('Conversations and activity','We store titles, questions, answers, uploaded images, chat memory and, for administrators, audio and transcripts. We record consent, role, dates, game, question and image counts, timing, tokens and costs to operate the service, manage spending and prevent abuse. Avoid unnecessary personal data in questions.'),
('Sharing and access','AWS hosts the app, Cognito handles sign-in and Neon hosts PostgreSQL. Google Vertex AI processes relevant content to interpret questions, generate titles and answers and verify responses. JudgeCall does not add your Google email or profile to model prompts. Image servers can receive your IP when loading card art. Administrators manage accounts and usage statistics. Langfuse can log administrator queries and is disabled for users and collaborators.'),
('Safeguards and use','We use HTTPS, session cookies and identity-based access controls. We limit access to service operations and support. We do not sell Google data, use it for ads or train AI models with it.'),
('Retention and deletion','We retain active accounts and keep history until you delete it or request account closure. The trash icon removes messages, attachments and memory for that thread from the active database. Separate quota and usage logs remain until cleanup with no fixed automatic expiry. Backups may persist during provider retention periods.'),
('Your choices','Request access, corrections or deletion of your account and data by emailing {contact} from your registered address. Revoke authorization through {google}. Disconnecting Google prevents new access through that connection but does not erase stored history.')]}


def pagina(lang, privacy):
    en = lang == 'en'
    label = 'Privacy policy' if en else 'Política de privacidad'
    contact = f'<a href="mailto:{MAIL}">{MAIL}</a>'
    google = '<a href="https://myaccount.google.com/connections">Google</a>'
    other = ('es' if en else 'en')
    switch = ('Español' if en else 'English')
    content = HOME[lang]
    if privacy:
        content = f'<h1>JudgeCall · {label}</h1>' + ''.join(
            f'<h2>{h}</h2><p>{p.format(contact=contact,google=google)}</p>' for h,p in POLICY[lang])
    else:
        content += '<a class="cta" href="/entrar/google">' + ('Continue with Google' if en else 'Continuar con Google') + '</a>'
    return f"""<!doctype html><html lang="{lang}"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>JudgeCall · {label if privacy else ('TCG rules' if en else 'Reglas de TCG')}</title>
<link rel="icon" href="{ICON}">{INSTALL}<style>{STYLE}</style></head><body><main>
<header><a href="/?lang={lang}"><img width="48" height="48" alt="" src="{ICON}">Judge<b>Call</b></a>
<a href="/?{'privacidad=1&amp;' if privacy else ''}lang={other}">{switch}</a></header>
{content}<footer><a href="/?privacidad=1{'&amp;lang=en' if en else ''}">{label}</a>{contact}</footer>
</main></body></html>"""


class Portada:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http' and scope['method'] in ('GET','HEAD'):
            path = scope['path']
            if path in ICONS:
                icon = Path(__file__).parent / 'assets' / f'jc-{ICONS[path]}.png'
                return await FileResponse(icon, media_type='image/png')(scope, receive, send)
            if path == '/manifest.webmanifest':
                manifest = dict(name='JudgeCall', short_name='JudgeCall', start_url='/', scope='/',
                                display='standalone', theme_color='#060a21', background_color='#060a21',
                                icons=[dict(src=url, sizes=f'{size}x{size}', type='image/png')
                                       for url,size in ICONS.items() if size >= 192])
                response = JSONResponse(manifest, media_type='application/manifest+json')
                return await response(scope, receive, send)
            if path == '/entrar/local':
                return await Response(status_code=410)(scope, receive, send)
        if scope['type'] == 'http' and scope['method'] == 'GET' and scope['path'] == '/entrar/google':
            from streamlit.user_info import generate_login_redirect_url
            from streamlit.auth_util import validate_auth_credentials
            provider = 'google'
            validate_auth_credentials(provider)
            response = RedirectResponse(generate_login_redirect_url(provider), status_code=302,
                                        headers={'Cache-Control':'private, no-store'})
            return await response(scope, receive, send)
        if scope['type'] == 'http' and scope['method'] in ('GET','HEAD') and scope['path'] == '/':
            request = Request(scope)
            params = request.query_params
            privacy = params.get('privacidad') == '1'
            # Solo selecciona la vista. Streamlit y Cognito siguen verificando la sesión.
            if privacy or ('hilo' not in params and 'acceso' not in params and
                           not any(k.startswith('_streamlit_user') for k in request.cookies)):
                body = pagina('en' if params.get('lang') == 'en' else 'es', privacy)
                response = HTMLResponse(body, headers={'Cache-Control':'private, no-store',
                    'Content-Security-Policy':"default-src 'none'; img-src data: 'self'; manifest-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'"})
                return await response(scope, receive, send)
        return await self.app(scope, receive, send)
