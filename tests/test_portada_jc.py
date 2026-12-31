from starlette.responses import PlainTextResponse
from starlette.testclient import TestClient
from publico_jc import Portada


def test_vistas_publicas():
    c = TestClient(Portada(PlainTextResponse('streamlit')))
    for lang in ('es', 'en'):
        home = c.get('/?lang=' + lang)
        assert home.status_code == 200 and 'JudgeCall' in home.text
        assert 'Star Wars: Unlimited' in home.text and '/?privacidad=1' in home.text
        assert '/entrar/google' in home.text and '/entrar/local' in home.text
        assert 'no-store' in home.headers['cache-control']
        c.cookies.set('_streamlit_user','test')
        assert c.get('/').text == 'streamlit'
        policy = c.get('/?privacidad=1&lang=' + lang)
        assert all(t in policy.text for t in ('JudgeCall','Google','Cognito','Neon','Vertex AI','asistentereglastcg@gmail.com'))
        assert '<script' not in policy.text and '/entrar/google' not in policy.text
        c.cookies.clear()
    for path in ('/?hilo=demo','/oauth2callback','/auth/login','/_stcore/health','/entrar/otro'):
        assert c.get(path).text == 'streamlit'


def test_entradas(monkeypatch):
    from streamlit import auth_util, user_info
    monkeypatch.setattr(auth_util, 'validate_auth_credentials', lambda p: None)
    monkeypatch.setattr(user_info, 'generate_login_redirect_url', lambda p: '/auth/login?provider=' + p)
    c = TestClient(Portada(PlainTextResponse('streamlit')))
    for path, provider in [('local','default'), ('google','google')]:
        r = c.get('/entrar/' + path + '?next=https://example.com', follow_redirects=False)
        assert r.status_code == 302 and r.headers['location'] == '/auth/login?provider=' + provider
        assert 'no-store' in r.headers['cache-control']
