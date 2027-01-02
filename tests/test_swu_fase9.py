"""Regresiones independientes del banco de evaluación. Sin red ni credenciales."""
import json
from types import SimpleNamespace
import pytest

import dictamen_swu as d
import clientes
import servicios
from caras_swu import LIDERES, proyectar, coincide
from cartas_swu_db import TIPOS
from contexto_swu import resolver, JUEGO
from seleccion_swu import buscar, formatear
from vision_swu import Copia
from reglas_crag import ReglasCRAG


def ficha(**kw):
    datos = dict(nombre='Prueba', tipo='Unit', codigo_ref='TST-001', idioma='es',
                 notas=[], textos={}, titulos={'en':['Prueba',None]}, aspectos={})
    return proyectar({**datos, **kw})


def test_lideres_y_textos_por_cara():
    assert len(LIDERES)==180
    assert all(set(c)=={'anverso','reverso'} for c in LIDERES.values())
    f=ficha(codigo_ref='TWI-017', tipo='Leader', tipo_secundario='Leader',
            aspectos=dict(Cunning=1,Villainy=1,Heroism=1),
            textos=dict(anverso=dict(texto='Crea una ficha',corregido=False),
                        reverso=dict(texto='Este líder empieza la partida. Roba.',corregido=False)))
    assert 'Roba' in f['textos']['anverso']['texto']
    assert f['caras']['reverso']['aspectos']==['Cunning','Villainy']
    assert f['aspectos']==dict(Cunning=1,Heroism=1)
    assert 'Canciller Palpatine' in formatear(f) and 'Darth Sidious' in formatear(f)
    assert coincide(dict(nombre='Darth Sidious',cara='reverso',aspectos=['Villainy','Cunning']),f,TIPOS)
    assert not coincide(dict(nombre='Darth Sidious',cara='anverso'),f,TIPOS)
    assert not coincide(dict(nombre='Canciller Palpatine',aspectos=['Villainy','Cunning']),f,TIPOS)


def test_aspectos_cero_repetidos_ilimitados_y_desconocidos():
    assert ficha()['caras']['anverso']['aspectos']==[]
    assert ficha(tipo='Leader')['caras']['reverso']['aspectos'] is None
    assert ficha(tipo='Leader',codigo_ref='SEC-018')['caras']['anverso']['aspectos']==['Cunning']*2
    f=ficha(aspectos={'Vigilance':6})
    c=Copia(aspectos=['Vigilancia']*6)
    assert coincide(c.model_dump(exclude_none=True),f,TIPOS)
    assert not coincide({'aspectos':['Vigilance']},f,TIPOS)
    assert Copia(aspectos=['?']).aspectos is None


def test_rasgo_no_es_subtitulo_y_conflictos():
    f=ficha(rasgos=['Tactic'],coste=3,tipo='Event')
    assert coincide(dict(nombre='Prueba',subtitulo='TACTIC',coste=3),f,TIPOS)
    for campo in [dict(nombre='Otra'),dict(subtitulo='Otro'),dict(coste=2),
                  dict(tipo='Base'),dict(rasgos=['Otro']),dict(aspectos=['Command'])]:
        assert not coincide({'nombre':'Prueba',**campo},f,TIPOS)


def test_resolucion_visual_sin_historial_y_con_indice_espurio():
    r=resolver({'observadas_swu':[dict(codigo='SOR-087')]},{'indices_swu':[1]},[])
    assert r['referencias_swu']==['SOR-087']


def test_ambiguedad_visual_filtra_solo_con_evidencia():
    opciones=[dict(carta_id=k,exacta=True) for k in ('a','b')]
    def servicio(refs):
        if refs==['Prueba']:
            return dict(resultados=[dict(estado='ambigua',total=2,candidatas=opciones)],fichas={})
        return dict(fichas={'a':ficha(coste=3),'b':ficha(coste=4)})
    e=dict(referencias_swu=['Prueba'],origenes_swu=[dict(nombre='Prueba',coste=4)])
    assert buscar(e,servicio)['lote_swu']['resultados'][0]['carta_id']=='b'
    e['origenes_swu'][0].pop('coste')
    assert buscar(e,servicio)['lote_swu']['resultados'][0]['estado']=='ambigua'


def test_una_relectura_como_maximo():
    llamadas=[]
    def releer(*args):
        llamadas.append(1)
        return dict(escena='carta',cartas=[dict(nombre='Prueba')])
    e=dict(referencias_swu=['Otra'],origenes_swu=[dict(nombre='Otra',alta=False)],
           consulta='imagen', textos_imagenes=['imagen'],rutas_imagenes=['ruta'])
    r=buscar(e, lambda _: dict(resultados=[dict(estado='sin_coincidencia')],fichas={}),releer)
    assert len(llamadas)==1 and 'No he encontrado' in r['respuesta']


@pytest.mark.parametrize('op,nums,esperado',[
    ('vida',[6,0,0,7],-1),('vida',[4,1,1,6],0),('fuerza',[3,2,-1],4),
    ('exceso',[5,3],2),('exceso',[2,4],0),('maximo',[4,4],1),
    ('maximo',[5,4],0),('minimo',[5,6],0),('minimo',[5,5],1)])
def test_aritmetica(op,nums,esperado):
    assert d.calcular(op,nums)==esperado


def test_penalizacion_multiconjunto():
    assert d.calcular('coste',[4,-1],['Cunning']*4,['Cunning']*2+['Command'])==7
    assert d.calcular('coste',[1,-3],[],[])==0
    with pytest.raises(ValueError):
        d.calcular('coste',[2,0],['?'],[])


CARTAS=[dict(origen='catalogo_swu',id='TST-001',contenido=ficha())]
OK=dict(estado='resolver',conclusion='Sí.',fundamentos=[dict(texto='El límite es inclusivo.',fuentes=[])],calculos=[])


def test_efecto_literal_sin_embedding(monkeypatch):
    sistema=ReglasCRAG(cliente=object(),db=object())
    monkeypatch.setattr(sistema,'_embeddings',lambda *_:pytest.fail())
    monkeypatch.setattr(d,'pedir',lambda *_:OK)
    res=sistema.consultar('¿Se incluye el límite?',JUEGO,cartas=CARTAS)
    assert res.respuesta.startswith('**Sí.**') and not res.fragmentos and res.control_swu is not None


def test_regla_externa_necesita_evidencia(monkeypatch):
    sistema=ReglasCRAG(cliente=object(),db=object())
    monkeypatch.setattr(d,'pedir',lambda *_:dict(estado='falta_regla'))
    monkeypatch.setattr(sistema,'_embeddings',lambda *_:[[0]])
    monkeypatch.setattr(sistema,'_buscar',lambda *a,**k:[])
    assert sistema.consultar('¿Quién actúa primero?',JUEGO,cartas=CARTAS).estado=='insuficiente'


@pytest.mark.parametrize('ultimo,esperado',[('ok','corregida'),('contradiccion','no_respaldada')])
def test_contradiccion_revalida_y_corta(monkeypatch,ultimo,esperado):
    respuestas=iter([dict(estado='contradiccion',fallos=['coherencia'],inversion=False,detalle='Invierte conclusión'),OK,
                     dict(estado=ultimo,detalle='',fallos=[] if ultimo=='ok' else ['coherencia'],inversion=True),
                     dict(eleccion='correccion',fuente='F1',extracto='The limit is inclusive.')])
    monkeypatch.setattr(d,'pedir',lambda *_:next(respuestas))
    t,v=d.validar(None,'¿Se incluye?','No. Se incluye.',
                  [dict(contenido='The limit is inclusive.',fuente=dict(documento='D',paginas='1'))],CARTAS,{})
    assert v==esperado and bool(t)==(ultimo=='ok')
    assert next(respuestas,None) is None


def test_rechazar_resultado_aritmetico_erroneo(monkeypatch):
    op=dict(operacion='maximo',numeros=[5,4],resultado=1,exigidos=[],aportados=[])
    monkeypatch.setattr(d,'pedir',lambda *_:dict(OK,calculos=[op]))
    _,control=d.generar(None,'Pregunta',[],CARTAS)
    assert 'resultado es 0' in control['fallo']


def test_router_limita_504(monkeypatch):
    llamadas=[]
    class Transitorio(Exception):
        code=504
    def fallo(**kw):
        llamadas.append(1)
        raise Transitorio()
    monkeypatch.setattr(servicios,'cliente_general',lambda:SimpleNamespace(models=SimpleNamespace(generate_content=fallo)))
    monkeypatch.setattr(servicios,'llamar_gemini',lambda *a,**kw:clientes.llamar_gemini(*a,**kw,dormir=lambda _:None))
    decision=servicios.servicios_reales().decidir('¿Qué pasa con esta carta?',[],[JUEGO])
    assert len(llamadas)==2 and decision['origen']=='error_tecnico'
