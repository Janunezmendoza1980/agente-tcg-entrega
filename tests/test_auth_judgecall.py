from urllib.parse import parse_qs, urlparse
import acceso


def test_cierre_personalizado(monkeypatch):
    import streamlit.web.server.starlette.starlette_auth_routes as rutas
    monkeypatch.setattr(rutas, 'build_logout_url', lambda *args: 'original')
    acceso.adaptar_cierre_cognito()
    for host in ('auth.judgecall.app', 'demo.auth.eu-north-1.amazoncognito.com'):
        url = rutas.build_logout_url('https://' + host + '/logout', 'client',
                                     'https://judgecall.app/oauth2callback', 'test')
        assert parse_qs(urlparse(url).query) == {'client_id':['client'], 'logout_uri':['https://judgecall.app/']}
    for url in ('https://auth.judgecall.app.example/logout', 'http://auth.judgecall.app/logout'):
        assert rutas.build_logout_url(url, 'client', 'https://judgecall.app/') == 'original'
