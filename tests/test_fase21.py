from types import SimpleNamespace
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from conftest import servicios_falsos
from grafo import construir_grafo
from seleccion_swu import JUEGO
from visor_jc import entradas, documentar
from router_mixto import validar_decision_modelo

CFG={'configurable':{'thread_id':'legal'}}
CARTAS=[dict(carta_id=str(i),nombre='Vader',codigo_ref=ref,tipo='Unit',
             imagenes={'anverso':{'es':'imagen'+str(i)}}) for i,ref in enumerate(['SOR-087','ASH-243'])]


def grafo(decision, llamadas):
    def buscar(refs):
        if refs==['Vader']:
            return dict(resultados=[dict(estado='ambigua',total=2,candidatas=CARTAS)], fichas={})
        seleccion=[next(c for c in CARTAS if ref in (c['codigo_ref'],c['carta_id'])) for ref in refs]
        return dict(resultados=[dict(estado='identificada',carta_id=c['carta_id']) for c in seleccion],
                    fichas={c['carta_id']:c for c in seleccion})
    def legal(args):
        llamadas.append(args)
        return dict(dictamen_swu='Dictamen '+str(args['carta']))
    s,r=servicios_falsos(juegos=lambda:[JUEGO],cartas_swu=buscar,banlist=legal,
        decisiones=[dict(ruta='banlist',juego=JUEGO,formato='Premier',**decision)])
    return construir_grafo(s,InMemorySaver()),r


@pytest.mark.parametrize('seleccion',['ASH-243','2','cancelar'])
def test_legalidad_elige_antes_de_mcp(seleccion):
    llamadas=[]
    g,r=grafo(dict(carta='Vader'),llamadas)
    pausa=g.invoke(dict(pregunta='¿Puedo usar Vader en Premier?'),CFG)
    assert not llamadas and len(pausa['__interrupt__'][0].value['opciones'])==2
    fin=g.invoke(Command(resume=seleccion),CFG)
    assert not r.reglas
    if seleccion=='cancelar':
        assert not llamadas and not fin['galeria_swu']
    else:
        assert llamadas==[dict(juego=JUEGO,formato='Premier',carta='ASH-243')]
        assert fin['galeria_swu'][0]['imagenes']==CARTAS[1]['imagenes']
        assert 'Dictamen ASH-243' in fin['respuesta']


@pytest.mark.parametrize('carta',[None,'HMW','Homeworlds'])
def test_listas_y_sets_sin_catalogo(carta):
    llamadas=[]
    g,_=grafo(dict(carta=carta),llamadas)
    fin=g.invoke(dict(pregunta='¿Qué es legal en Premier?'),CFG)
    assert llamadas[0]['carta']==carta and not fin['galeria_swu']


def test_varias_cartas():
    llamadas=[]
    refs=['ASH-243','SOR-087']
    g,_=grafo(dict(cartas_swu=refs),llamadas)
    fin=g.invoke(dict(pregunta='¿Puedo usar ASH-243 y SOR-087 en Premier?'),CFG)
    assert [a['carta'] for a in llamadas]==refs
    assert [c['codigo'] for c in fin['galeria_swu']]==refs
    d=validar_decision_modelo(dict(ruta='banlist',juego=JUEGO,cartas_swu=refs,solo_ficha=True),[JUEGO])
    assert d['cartas_swu']==refs and not d['solo_ficha']


def test_visor():
    f=dict(documento='SWH_Comp_Rules_v9_0',referencia='5.2.1',paginas='22',version='9.0')
    t='Setup. a. First. b. Second.'
    res=SimpleNamespace(fuentes=[f],fragmentos=[dict(fuente=f,contenido=t),dict(fuente={},contenido='privado')])
    items=entradas(documentar(res))
    assert items[-1]['ref']=='5.2.1.b' and items[-1]['contexto']==t
    assert items[-1]['pdf'].endswith('#page=22')
    assert 'privado' not in str(items) and 'extracto' not in f


def test_set_repetido_no_lanza_seleccion():
    llamadas=[]
    g,_=grafo(dict(carta='HMW',cartas_swu=['Homeworlds']),llamadas)
    fin=g.invoke(dict(pregunta='¿Está Homeworlds en Premier?'),CFG)
    assert llamadas[0]['carta']=='HMW' and not fin['galeria_swu']


def test_reutilizar_eleccion_en_legalidad():
    llamadas=[]
    g,_=grafo(dict(carta='ASH-243'),llamadas)
    r=g.invoke(dict(pregunta='¿Puedo usar ASH-243 en Premier?'),CFG)
    assert r['mensajes'][-2]['copias_swu'][0]['codigo']=='ASH-243'
    assert len(llamadas)==1


def test_sin_traduccion_para_otra_redaccion():
    f=dict(documento='SWH_Comp_Rules_v9_0',referencia='5.2.1',paginas='22',version='9.0',
           extracto='d. Shuffle decks and draw opening hands. Each player shuffles their deck, then draws 5 cards.')
    assert entradas([f])[0]['es'] is None


def test_visor_sin_traduccion_remota():
    import visor_jc
    from unittest.mock import Mock
    componente = Mock()
    from unittest.mock import MagicMock
    st = MagicMock()
    visor_jc.fuentes_chat(st, [dict(documento='Reglas', paginas='1', extracto='Draw a card.')],
                     [], 'ejemplo', componente, Mock())
    componente.assert_called_once()
    params = componente.call_args.kwargs
    assert set(params)=={'key', 'data'}
    assert set(params['data'])=={'items','en','prefijo'}
    assert params['data']['items'][0]['texto']=='Draw a card.'
    assert not hasattr(visor_jc, 'traducir')
