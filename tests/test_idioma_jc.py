from types import SimpleNamespace
import pytest
import clientes
import idioma_jc as i
import titulos_jc
from legalidad_swu import consultar
from herramienta import formatear_banlist
from router_mixto import decidir_por_reglas
from seleccion_swu import formatear


@pytest.fixture
def ingles():
    token = i.idioma.set('en')
    try:
        yield
    finally:
        i.idioma.reset(token)


def test_idioma_por_contexto(ingles):
    from contextvars import Context
    assert Context().run(i.idioma.get) == 'es'
    assert 'English' in i.instrucciones('en español')
    assert i.paso('Identificando la consulta…') == 'Understanding your question…'
    assert 'Suspended cards' in formatear_banlist(consultar(None,'Premier'))
    assert 'rotated out' in formatear_banlist(consultar('SOR','Premier'))


def test_ficha_ingles(ingles):
    data = dict(nombre='Example',tipo='Unit',coste=1,vida=3,codigo_ref='SOR-001',
                aspectos={'Heroism':1},textos={'anverso':dict(texto='Shielded',corregido=False)},notas=[])
    texto = formatear(data)
    for t in ('Heroism','Front','HP 3','cost 1','Shielded','Unit'):
        assert t in texto


@pytest.mark.parametrize('mensaje',['SWU, ¿es HMW legal en Premier?', 'SWU, is HMW legal in Premier?'])
def test_router(mensaje):
    d = decidir_por_reglas(mensaje,['star_wars_unlimited'])
    assert (d['ruta'], d['carta'], d['formato']) == ('banlist','HMW','Premier')


@pytest.mark.parametrize('texto,esperado',[('Vader y sus tropas','Vader y sus tropas'),('<script>',None),('a'*80,None)])
def test_resumen(monkeypatch,texto,esperado):
    def llamada(tipo,funcion,max_intentos,modelo):
        assert max_intentos == 1
        return SimpleNamespace(text=texto)
    monkeypatch.setattr(clientes,'llamar_gemini',llamada)
    assert titulos_jc.resumir('¿Qué hace Vader?') == esperado


def test_fallo_resumen(monkeypatch):
    def fallo(*a,**kw):
        raise TimeoutError
    monkeypatch.setattr(clientes,'llamar_gemini',fallo)
    assert titulos_jc.resumir('¿Qué hace Vader?') is None
