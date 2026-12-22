"""Pruebas locales. Las imágenes del catálogo no son adjuntos del usuario."""
import json
from types import SimpleNamespace
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import cartas_swu_db as db
from conftest import servicios_falsos
from grafo import construir_grafo
from imagenes_swu import url_cdn, imagenes
from scripts.importar_swu import crear_texto
from seleccion_swu import JUEGO

CDN = 'https://cdn.starwarsunlimited.com/'
ES = CDN + '/card_010_es.png'
EN = CDN + 'card_010_en.png'
REV = CDN + 'card_back.png'


@pytest.mark.parametrize('url', [None, '', CDN + '../avatar.png', CDN + 'foo.svg',
    CDN + 'a.png?param=1', CDN + 'texto.png#fragmento',
    'https://cdn.starwarsunlimited.com.example.test/f.png',
    'http://cdn.starwarsunlimited.com/f.png', 'data:image/png;base64,abc'])
def test_solo_cdn_y_archivos_validos(url):
    assert url_cdn(url) is None


def test_importacion_y_respaldo_por_cara():
    c=dict(name='Carta',subtitle=None,id='SOR_010',frontText=None,backText=None,
           doubleSided=True,epicAction=None,deployBox=None,additionalRulings=[])
    t=dict(name={'es':'Carta'}, front_image_url={'es':ES,'en':EN},back_image_url={'en':REV})
    textos={l:crear_texto(c,t,'uuid',l) for l in ('es','en')}
    assert imagenes(textos)=={'anverso':{'es':ES,'en':EN},'reverso':{'en':REV}}
    assert not crear_texto(dict(c,doubleSided=False),t,'uuid','en')['imagen_reverso_url']
    with pytest.raises(ValueError,match='URL'):
        crear_texto(c,dict(t,front_image_url={'en':'https://example.test/a.png'}),'uuid','en')


def test_mcp_devuelve_imagenes_de_ambos_idiomas():
    fila = dict(pos=0,total=1,exacta=True,carta_id='x',nombre='Vader',subtitulo=None,
                tipo='Leader',coste=7,codigo_ref='SOR-010',frente_es=ES,frente_en=EN,dorso_es=REV)
    conn=SimpleNamespace(execute=lambda *_:[fila])
    urls=db._resolver(conn,[{}],'es')[0]['candidatas'][0]['imagenes']
    assert urls=={'anverso':{'es':ES,'en':EN},'reverso':{'es':REV}}
    t=dict(nombre='Vader',subtitulo=None,fuente='url',correcciones={}, idioma='es',
           imagen_anverso_url=ES,imagen_reverso_url=REV)
    en=dict(t,idioma='en',imagen_anverso_url=EN,imagen_reverso_url=None)
    f=db._ficha({'textos':{'es':t,'en':en},'notas':None},'es','completo')
    assert f['imagenes']==urls


def test_galeria_separada_de_las_evidencias_del_modelo():
    evidencias=[]
    carta=dict(carta_id='uid',nombre='Vader',codigo_ref='SOR-010',tipo='Leader',coste=7,
               imagenes={'anverso':{'es':ES}},textos={},notas=[],fuente='url')
    def resolver(refs):
        if refs==['Vader']:
            return dict(resultados=[dict(estado='parcial',total=1,candidatas=[carta])], fichas={})
        return dict(resultados=[dict(estado='identificada',carta_id='uid')],fichas={'uid':carta})
    s,_=servicios_falsos(juegos=lambda:[JUEGO],cartas_swu=resolver,decisiones=[
        dict(ruta='reglas',juego=JUEGO,cartas_swu=['Vader']),dict(ruta='directo')],
        validar_respuesta=lambda p,r,e:evidencias.extend(e) or True)
    g=construir_grafo(s,InMemorySaver())
    cfg={'configurable':{'thread_id':'prueba'}}
    pausa=g.invoke({'pregunta':'¿Puede atacar Vader?'},cfg)
    assert pausa['__interrupt__'][0].value['opciones'][0]['imagenes']==carta['imagenes']
    r=g.invoke(Command(resume='SOR-010'),cfg)
    assert r['galeria_swu'][0]['imagenes']==carta['imagenes']
    assert evidencias and r['contexto_cartas']
    assert CDN not in json.dumps([r['mensajes'],r['contexto_cartas'],evidencias,r['consulta_resuelta']])
    assert not g.invoke({'pregunta':'Gracias'},cfg)['galeria_swu']
