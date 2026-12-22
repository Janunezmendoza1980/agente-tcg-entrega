"""Contrato MCP, selección de cartas y reanudación. Sin red ni modelos."""
import asyncio
import json
from types import SimpleNamespace
import pytest
from mcp.shared.memory import create_connected_server_and_client_session
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
import cartas_swu_db as db
from cliente_mcp_banlist import ErrorMCP
from conftest import servicios_falsos
from grafo import construir_grafo
from mcp_banlist import mcp
from router_mixto import decidir_por_reglas, validar_decision_modelo
from seleccion_swu import JUEGO

OPCIONES = {
    'Darth Vader': [('SOR-010','Líder'), ('SOR-087','Al mando de la Primera Legión')],
    'Luke Skywalker': [('SOR-051','Caballero Jedi'), ('JTL-094','¿Sigues conmigo?')],
}


def lote(refs):
    fichas, resultados = {}, []
    for ref in refs:
        if ref in OPCIONES:
            cs = [dict(carta_id=codigo, codigo_ref=codigo, tipo='Leader' if codigo=='SOR-010' else 'Unit',
                       nombre=ref, subtitulo=sub, coste=7) for codigo, sub in OPCIONES[ref]]
            resultados.append(dict(estado='ambigua', total=len(cs), candidatas=cs))
        elif ref == 'ausente':
            resultados.append(dict(estado='sin_coincidencia', total=0, candidatas=[]))
        else:
            fichas[ref] = dict(carta_id=ref, codigo_ref=ref, nombre='Elegida', tipo='Unit',
                               fuente='https://example.test', aspectos={'Command':1},
                               notas=[{'categoria':'aclaracion','texto':'Nota sin zona'}], textos={})
            resultados.append(dict(estado='identificada', carta_id=ref))
    return dict(resultados=resultados, fichas=fichas)


def test_publicacion_y_contrato(monkeypatch):
    monkeypatch.setattr(db,'consultar',lambda refs, idioma, detalle: lote(refs))
    async def comprobar():
        async with create_connected_server_and_client_session(mcp) as sesion:
            tools = {t.name:t for t in (await sesion.list_tools()).tools}
            for nombre in ('buscar_cartas_swu','consultar_cartas_swu'):
                assert tools[nombre].annotations.readOnlyHint
            res = await sesion.call_tool('consultar_cartas_swu', {'referencias':['Darth Vader']})
            assert not res.isError
            contenido = res.structuredContent or json.loads(res.content[0].text)
            assert contenido['resultados'][0]['total'] == 2
            invalida = await sesion.call_tool('buscar_cartas_swu', {'consulta':'%','limite':0})
            assert invalida.isError
    asyncio.run(comprobar())


@pytest.mark.parametrize('refs',[[], ['x']*13, [''], ['%_'], ['texto\nlargo'], [None], 'x'*121])
def test_validar_antes_de_conectar(refs):
    with pytest.raises(ValueError):
        db.consultar(refs)


def test_codigos_y_nombres():
    assert db._referencia('sor_87',0)['codigo'] == 'SOR-087'
    assert db._referencia('SOR-T01',0)['codigo'] == 'SOR-T001'
    assert db._referencia('C-3PO',0)['clave'] == 'c3po'
    assert db._referencia('¿Sigues conmigo?',0)['clave'] == 'siguesconmigo'
    assert db._tipo('Lider') == 'Leader'


def test_parcial_o_limite_uno_no_se_convierten_en_confirmacion():
    for total, exacta, estado in [(2,True,'ambigua'),(1,False,'parcial'),(1,True,'identificada')]:
        fila = dict(pos=0,total=total,exacta=exacta,carta_id='x',nombre='Vader',subtitulo=None,
                    tipo='Unit',coste=7,codigo_ref='SOR-087')
        conn = SimpleNamespace(execute=lambda *_: [fila])
        assert db._resolver(conn,[{}],'es',limite=1)[0]['estado'] == estado


def test_correccion_inglesa_prevalece_y_nota_marca_idioma():
    t = dict(nombre='Prueba', subtitulo=None, fuente='url', idioma='es',
             anverso='Sin corregir', correcciones={})
    en = dict(t, idioma='en', correcciones={'anverso':'New text'})
    f = db._ficha({'textos':{'es':t,'en':en},'notas':[dict(texto_en='Only EN')]},'es','completo')
    assert f['textos']['anverso'] == {'texto':'New text','corregido':True,'idioma':'en'}
    assert f['notas'][0]['idioma']=='en'


def doble(refs, **kw):
    d = dict(ruta='reglas', juego=JUEGO, cartas_swu=refs)
    return servicios_falsos(decisiones=[d], juegos=lambda:[JUEGO], cartas_swu=lote, **kw)


def test_dos_selecciones_conservan_pregunta_y_validacion():
    pruebas = []
    s,reg = doble(list(OPCIONES),validar_respuesta=lambda p,r,e: pruebas.extend(e) or True)
    g = construir_grafo(s,InMemorySaver())
    cfg = {'configurable':{'thread_id':'A'}}
    pregunta = '¿Cómo interactúan Darth Vader y Luke Skywalker?'
    r = g.invoke({'pregunta':pregunta},cfg)
    assert r['__interrupt__'][0].value['pos'] == 0 and not reg.reglas
    assert not g.get_state({'configurable':{'thread_id':'B'}}).tasks
    r = g.invoke(Command(resume='SOR-087'),cfg)
    assert r['__interrupt__'][0].value['pos'] == 1 and not reg.reglas
    r = g.invoke(Command(resume='2'),cfg)
    assert reg.reglas == [(pregunta,JUEGO)] and len(reg.decidir)==1
    assert [c['codigo_ref'] for c in r['fichas_swu']] == ['SOR-087','JTL-094']
    assert [e['fuente']['tipo'] for e in pruebas[1:]] == ['catalogo_swu']*2
    assert 'SOR-087' in r['mensajes'][0]['content']


def test_cancelar_o_codigo_invalido_no_eligen_una_carta():
    s,reg = doble(['Darth Vader'])
    g = construir_grafo(s,InMemorySaver())
    cfg = {'configurable':{'thread_id':'C'}}
    g.invoke({'pregunta':'¿Y Vader?'},cfg)
    assert '__interrupt__' in g.invoke(Command(resume='JTL-999'),cfg)
    r = g.invoke(Command(resume='cancelar'),cfg)
    assert 'cancelada' in r['respuesta'] and not reg.reglas and not r['fichas_swu']


def test_ausente_y_fallo_mcp():
    s,reg = doble(['ausente'])
    for fallo in (False,True):
        if fallo:
            def error(*args):
                raise ErrorMCP('detalle privado')
            s.cartas_swu=error
        g=construir_grafo(s,InMemorySaver())
        r=g.invoke({'pregunta':'¿Qué hace?'},{'configurable':{'thread_id':'D'}})
        assert not reg.reglas and 'privado' not in r['respuesta']
        assert ('inventario' if fallo else 'no he encontrado') in r['respuesta'].lower()


def test_router_limita_cartas():
    assert validar_decision_modelo(dict(ruta='reglas',juego=JUEGO,cartas_swu=['a']*13),[JUEGO])['ruta']=='aclarar'


@pytest.mark.parametrize('texto', ['Ficha SWU Darth Vader', '/carta swu Darth Vader'])
def test_ficha_explicita_sin_modelo(texto):
    d=decidir_por_reglas(texto,[JUEGO])
    assert d['cartas_swu']==['Darth Vader'] and d['solo_ficha']
    assert decidir_por_reglas(texto,['magic_the_gathering']) is None


def test_aclaracion_no_arrastra_selecciones_entre_turnos():
    s,reg=servicios_falsos(decisiones=[
        dict(ruta='reglas',juego=JUEGO,cartas_swu=['Darth Vader']),
        dict(ruta='reglas',juego='magic_the_gathering')],
        juegos=lambda:[JUEGO,'magic_the_gathering'], cartas_swu=lote)
    g=construir_grafo(s,InMemorySaver())
    cfg={'configurable':{'thread_id':'E'}}
    g.invoke({'pregunta':'¿Y Darth Vader?'},cfg)
    g.invoke(Command(resume='2'),cfg)
    siguiente=g.invoke({'pregunta':'¿Cómo bloqueo en Magic?'},cfg)
    assert not siguiente['fichas_swu'] and not siguiente['contexto_cartas']
    assert len(reg.reglas)==2


def test_web_elegir_carta_y_retornar_al_mismo_hilo(tmp_path,monkeypatch):
    st=pytest.importorskip('streamlit')
    from streamlit.testing.v1 import AppTest
    import config
    import servicios
    s,reg = servicios_falsos(
        decisiones=[dict(ruta='reglas',juego=JUEGO,cartas_swu=['Darth Vader'],solo_ficha=True)],
        juegos=lambda:[JUEGO],cartas_swu=lote)
    monkeypatch.setattr(config,'RUTA_CHECKPOINTS',tmp_path/'estado'/'checkpoints.sqlite')
    monkeypatch.setattr(servicios,'servicios_reales',lambda:s)
    st.cache_resource.clear()
    at=AppTest.from_file(str(config.RAIZ/'app.py'),default_timeout=30).run()
    at.chat_input[0].set_value('¿Qué hace Darth Vader?').run()
    assert not at.exception and at.chat_input[0].disabled
    hilo=at.session_state.thread_id
    assert any('Al mando' in b.label for b in at.button)
    at.button(key=f'swu_{hilo}_0_SOR-087').click().run()
    assert not at.exception and not at.chat_input[0].disabled
    assert len(at.session_state.mensajes)==2 and len(reg.decidir)==1
    assert 'SOR-087' in at.session_state.mensajes[1]['content']
    st.cache_resource.clear()
