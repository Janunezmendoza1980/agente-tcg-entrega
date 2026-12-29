import asyncio
import tomllib
from urllib.parse import parse_qs,urlsplit
from arranque_tcg import configurar
from streamlit.web.server.starlette import starlette_auth_routes as rutas
from streamlit.runtime.secrets import AttrDict
def test_acceso_directo(monkeypatch):
    texto = """[auth]
redirect_uri = "https://app.example/oauth2callback"
client_id = "client"
client_secret = "ejemplo"
cookie_secret = "ejemplo"
server_metadata_url = "https://example.org/.well-known/openid-configuration"
"""
    auth = AttrDict(tomllib.loads(configurar(texto))['auth'])
    monkeypatch.setattr(rutas,'get_secrets_auth_section',lambda:auth)
    for nombre in ('google','default'):
        cliente,uri = rutas._create_oauth_client(nombre)
        async def metadata():
            return {'authorization_endpoint':'https://example.org/oauth2/authorize'}
        monkeypatch.setattr(cliente,'load_server_metadata',metadata)
        payload = asyncio.run(cliente.create_authorization_url(uri))
        parametros = parse_qs(urlsplit(payload['url']).query)
        assert parametros.get('identity_provider') == (['Google'] if nombre=='google' else None)
        assert parametros['state'] and parametros['nonce']
        assert parametros['redirect_uri'] == [uri]
