"""Regresiones de listas de suspensiones y consultas de formato en el mismo hilo."""
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from conftest import servicios_falsos
from grafo import construir_grafo
from idioma_jc import idioma
import legalidad_swu as l
from seleccion_swu import JUEGO, galeria_suspensiones
from cliente_mcp_banlist import ErrorMCP


@pytest.mark.parametrize('lengua,pregunta,segunda,esperado',[
    ('es','que cartas suspendidas hay en SWU?', 'está suspendida data vault en twin suns?',
     'legal, no está suspendida'),
    ('en','Which cards are suspended in SWU?', 'Is Data Vault suspended in Twin Suns?',
     'legal, not suspended')])
def test_dos_turnos(monkeypatch,lengua,pregunta,segunda,esperado):
    llamadas=[]
    def buscar(refs):
        llamadas.append(refs)
        codigos=['JTL-024' if r.lower()=='data vault' else r for r in refs]
        return dict(fichas={c:dict(carta_id=c,nombre='Data Vault' if c=='JTL-024' else c,
                    codigo_ref=c,tipo='Base',imagenes={'anverso':{lengua:'url'}}) for c in codigos},
                    resultados=[dict(estado='identificada',carta_id=c) for c in codigos])
    monkeypatch.setattr(l.cartas_swu_db,'buscar',lambda c,limite:dict(estado='identificada',candidatas=[dict(codigo_ref=c)]))
    monkeypatch.setattr('eventos_swu.fuente_twin_suns',lambda:[dict(referencia='TR 9.3.1')])
    s,reg=servicios_falsos(juegos=lambda:[JUEGO],cartas_swu=buscar,
        banlist=lambda a:l.consultar(a['carta'],a['formato']))
    g=construir_grafo(s,InMemorySaver())
    cfg={'configurable':{'thread_id':'regresion'}}
    token=idioma.set(lengua)
    try:
        lista=g.invoke(dict(pregunta=pregunta),cfg)
        assert len(llamadas)==1
        assert [x['formato_swu'] for x in lista['galeria_swu']]==['Premier']*5+['Eternal']
        assert all(x['imagenes'] for x in lista['galeria_swu'])
        assert not lista['copias_swu']
        r=g.invoke(dict(pregunta=segunda),cfg)
        assert esperado in r['respuesta'] and 'Eternal' in r['respuesta']
        assert len(r['galeria_swu'])==1 and r['galeria_swu'][0]['codigo']=='JTL-024'
        assert r['fuentes'][-1]['referencia']=='TR 9.3.1'
        assert not reg.decidir and not reg.reglas
    finally:
        idioma.reset(token)


def test_ediciones_por_formato():
    versiones=l.restricciones_vigentes([('2027-01-01',{'Premier':{}}),
        ('2026-11-20',{'Premier':{'abc':'abc'},'Eternal':{'def':'def'}})])
    assert versiones['Premier']==('2027-01-01',{})
    assert versiones['Eternal'][1]=={'def':'def'}
    r=l.consultar(None,None)
    assert r['fechas_swu']=={'Premier':l.FECHA,'Eternal':l.FECHA,'Twin Suns':l.FECHA_GUIA}
    assert r['suspendidas_swu']['Twin Suns']==[]


def test_separacion_y_rotacion():
    assert l.evaluar('JTL-024','Eternal')=='suspendida'
    assert l.evaluar('JTL-024','Twin Suns').startswith('legal')
    assert l.evaluar('SOR','Twin Suns',True)=='legal'
    assert l.evaluar('SOR','Premier',True)=='fuera por rotación'
    assert 'ninguna' in l.consultar(None,'Twin Suns')['dictamen_swu']
    assert list(l.consultar(None,'Premier')['suspendidas_swu'])==['Premier']


def test_fallo_catalogo():
    def error(refs):
        raise ErrorMCP('sin conexión')
    assert not galeria_suspensiones({'Eternal':['JTL-024']},error)


def test_fuentes_unificadas():
    from visor_jc import agrupar, enlazar
    carta=dict(codigo='JTL-024')
    fuente=dict(tipo='catalogo_swu',titulo='Data Vault · JTL-024')
    regla=dict(documento='SWH_Comp_Rules_v9_0',referencia='5.2.1',paginas='22',
               extracto='Each player shuffles their deck, then draws 6 cards.')
    assert agrupar([fuente,regla,regla],[carta,carta])==([carta],[],[regla],[])
    for texto in ('«Each player shuffles their deck»','“regla 5.2.1”','§ 5.2.1',
                  'SWH_Comp_Rules_v9_0, pág. 22 · § 5.2.1'):
        label = '§ 5.2.1' if texto.startswith('SWH_') else texto
        assert enlazar(texto,[regla],'abc')==f'[{label}](#jc-regla-abc-0)'
    for texto in ('§ 5.2.10','§ 5.2.1.a','“Data Vault”','[§ 5.2.1](https://example.org)'):
        assert enlazar(texto,[regla],'abc')==texto
    assert enlazar('§ 5.2.1',[regla,dict(regla,paginas='23')],'abc')=='§ 5.2.1'


def test_enlace_guia_twin_suns():
    from visor_jc import enlazar
    regla=dict(documento='Comprehensive Event Guide v1.6',referencia='TR 9.3.1',
               paginas='54-55',extracto='Twin Suns')
    texto=l.consultar(None,'Twin Suns')['dictamen_swu']
    assert '(#jc-regla-t-0)' in enlazar(texto,[regla],'t')
    assert enlazar(texto,[],'t')==texto
