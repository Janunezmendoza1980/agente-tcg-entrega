from types import SimpleNamespace
import pytest
import control_tcg as t
import acceso
import presupuesto


@pytest.fixture
def web(monkeypatch):
    monkeypatch.setenv('APP_AUTH_MODE','oidc')
    monkeypatch.setenv('APP_OIDC_ISSUER','issuer')
    monkeypatch.setenv('APP_OIDC_SUBJECT','owner')
    monkeypatch.setenv('APP_OIDC_ADMIN_SUBJECT','owner')
    return acceso.propietario_heredado()


def test_panel_con_decimales_postgres(web,monkeypatch):
    from contextlib import contextmanager
    from decimal import Decimal
    from streamlit.testing.v1 import AppTest

    @contextmanager
    def lectura():
        yield SimpleNamespace(execute=lambda *_: SimpleNamespace(
            fetchone=lambda: dict(diario=2000000,mensual=30000000),fetchall=lambda: []))
    monkeypatch.setattr(t,'db',lectura)
    monkeypatch.setattr(t,'gasto',lambda _:dict(hoy=Decimal(500),mes=Decimal(500),pendiente=Decimal(0)))
    app = AppTest.from_string(f"import panel_tcg,streamlit as st;panel_tcg.panel(st,'{web}')").run()
    assert not app.exception
    assert app.metric[0].value == '0.0005 / 2.00 USD'


def test_admin_adicional_por_sujeto(web,monkeypatch):
    monkeypatch.setenv('APP_OIDC_ADMIN_SUBJECT','extra')
    segundo = acceso.clave_propietario('issuer','extra')
    assert t.administradores()=={segundo}
    assert acceso.propietario_heredado()==web
    assert not t.administrador(acceso.clave_propietario('otro','extra'))
    with pytest.raises(t.Limite):
        t.cambiar(web,segundo,False,True)
    assert not t.administrador(web)


def test_media_por_periodo():
    from panel_tcg import fila_costes
    f = dict(Cuenta='a',Perfil='Usuario',ID='1',consultas_hoy=0,imagenes_hoy=0,hoy=0,
             consultas_mes=2,imagenes_mes=3,mes=20000,pendiente_mes=2000,pendiente_hoy=0)
    assert fila_costes(f,'hoy')['USD/consulta'] is None
    mes = fila_costes(f,'mes')
    assert mes['USD/consulta']==0.01 and mes['Imágenes']==3 and mes['Consultas']==2


def test_google_aislado(web):
    u = dict(is_logged_in=True,iss='issuer',sub='new',email='admin@example.org',
             identities=[dict(providerName='Google',providerType='Google',userId='123')])
    assert not acceso.google(u,'issuer')
    u['cognito:username'] = 'Google_123'
    assert acceso.google(u,'issuer')
    assert not acceso.google(u,'other')
    assert not acceso.google(dict(u,is_logged_in=False),'issuer')
    assert not acceso.google(dict(u,identities='Google'),'issuer')
    assert not t.administrador(acceso.clave_propietario('issuer','new'))


def test_solo_admin(web):
    assert not t.voz_permitida()
    with pytest.raises(t.Limite):
        t.iniciar('otro',audio=True)
    with pytest.raises(t.Limite):
        t.cambiar('otro','otro',True,False)
    with pytest.raises(t.Limite):
        t.cambiar(web,web,False,True)
    with pytest.raises(t.Limite):
        t.guardar('otro',{},0,0)
    for uid in ('usuario','colaborador',web):
        token = t.activo.set((uid,123,False))
        try:
            assert t.voz_permitida() == (uid == web)
        finally:
            t.activo.reset(token)


@pytest.mark.parametrize('campo,valor',[('recientes',3),('usadas',10),('fotos',2)])
def test_cuotas(campo,valor):
    s = dict(recientes=0,minuto=3,usadas=0,consultas=10,fotos=0,imagenes=3)
    t.verificar(s,3,True)
    s[campo] = valor
    with pytest.raises(t.Limite):
        t.verificar(s,2,True)


def test_liberar_solo_si_hay_uso(web,monkeypatch):
    eventos = []
    def reserva(modelo,coste):
        eventos.append('reservado')
        return 1
    monkeypatch.setattr(t,'reservar',reserva)
    monkeypatch.setattr(t,'liquidar',lambda *args:eventos.append(args))
    obj = SimpleNamespace(usage_metadata=SimpleNamespace(prompt_token_count=100,
                          candidates_token_count=10,thoughts_token_count=10))
    kw = dict(model='gemini-3.5-flash',contents='texto',config=SimpleNamespace(max_output_tokens=150))
    presupuesto.protegido(lambda **_: obj,**kw)
    assert eventos == ['reservado',(1,363,120)]
    presupuesto.protegido(lambda **_: None,**kw)
    assert eventos[-1]=='reservado'


def test_sin_autorizacion_no_llama(web):
    for modelo in ['otro','gemini-3.5-flash','gemini-3.8-flash-lite-tts']:
        with pytest.raises(t.Limite):
            presupuesto.protegido(lambda **_: pytest.fail("No debe consumir"),model=modelo,
                                  contents='texto',config=SimpleNamespace(max_output_tokens=150))
