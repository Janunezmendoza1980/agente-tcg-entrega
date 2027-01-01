from acceso import autorizar_identidad


def test_solo_identidad_oidc_configurada():
    usuario = {'is_logged_in': True, 'iss': 'https://issuer', 'sub': 'propietario'}
    assert autorizar_identidad(usuario, 'https://issuer', 'propietario')
    assert not autorizar_identidad(usuario, 'https://otro', 'propietario')
    assert not autorizar_identidad(usuario, 'https://issuer', 'otra')
    assert not autorizar_identidad({**usuario, 'is_logged_in': False}, 'https://issuer', 'propietario')
    assert not autorizar_identidad(usuario, '', '')


def test_modo_oidc_falla_cerrado_sin_configuracion(monkeypatch):
    from acceso import proteger_interfaz
    import pytest
    class Parado(Exception): pass
    class St:
        def error(self, texto): self.mensaje = texto
        def stop(self): raise Parado
    monkeypatch.setenv('APP_AUTH_MODE', 'oidc')
    monkeypatch.delenv('APP_OIDC_ISSUER', raising=False)
    monkeypatch.delenv('APP_OIDC_SUBJECT', raising=False)
    with pytest.raises(Parado):
        proteger_interfaz(St())


def test_salida_cognito_usa_url_registrada():
    from acceso import url_salida_cognito
    from urllib.parse import parse_qs, urlparse
    url = url_salida_cognito('https://demo.auth.eu-north-1.amazoncognito.com/logout',
                            'cliente', 'https://demo.cloudfront.net/oauth2callback')
    assert parse_qs(urlparse(url).query) == {
        'client_id': ['cliente'], 'logout_uri': ['https://demo.cloudfront.net/']}


def test_identidad_estable_separa_emisor_y_sujeto():
    from acceso import clave_propietario
    assert clave_propietario('https://idp', 'alice') == clave_propietario('https://idp', 'alice')
    assert clave_propietario('https://idp', 'alice') != clave_propietario('https://idp', 'bob')
    assert clave_propietario('https://idp', 'alice') != clave_propietario('https://otro', 'alice')


def test_identidad_autorizada_no_dibuja_salida_antes_del_menu(monkeypatch):
    from acceso import clave_propietario, proteger_interfaz
    class Usuario(dict):
        is_logged_in = True
    class St:
        user = Usuario(is_logged_in=True, iss='https://idp', sub='alice', identities=[dict(providerName='Google',providerType='Google',userId='42')], **{'cognito:username':'Google_42'})
    monkeypatch.setenv('APP_AUTH_MODE', 'oidc')
    monkeypatch.setenv('APP_OIDC_ISSUER', 'https://idp')
    monkeypatch.setenv('APP_OIDC_SUBJECT', 'alice')
    assert proteger_interfaz(St()) == clave_propietario('https://idp', 'alice')


def test_rechazar_sesion_antigua(monkeypatch):
    from acceso import proteger_interfaz
    import pytest
    class Usuario(dict):
        is_logged_in = True
    class St:
        user = Usuario(is_logged_in=True, iss='https://idp', sub='alice')
        def error(self, msg): pass
        def button(self, msg): return False
        def stop(self): raise PermissionError
    monkeypatch.setenv('APP_AUTH_MODE', 'oidc')
    monkeypatch.setenv('APP_OIDC_ISSUER', 'https://idp')
    monkeypatch.setenv('APP_OIDC_SUBJECT', 'alice')
    with pytest.raises(PermissionError):
        proteger_interfaz(St())
