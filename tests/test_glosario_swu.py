import json
from pathlib import Path
import pytest
import glosario_swu as g
import dictamen_swu as d
import rag_documental as rag
import reglas_crag as crag
from grafo import construir_grafo
from conftest import servicios_falsos
from langgraph.checkpoint.memory import InMemorySaver


@pytest.mark.parametrize('c',sorted(set(g.catalogo().values())))
def test_par_bilingue(c):
    for pregunta in ('Sin '+g.normal(c.es), 'Without '+c.en):
        assert g.conceptos(pregunta)==(c,)
        assert c.en.lower() in rag.terminos(pregunta).split(' | ')
        datos=d.datos(pregunta,[],[])
        assert datos['pregunta']==pregunta
        assert datos['conceptos']=={c.id:[c.es,c.en]}


@pytest.mark.parametrize('texto',['Una unidad formidable', 'Vader es formidable.',
    'A formidable opponent', 'Un ataque formidable y rápido', 'Quiero abrumar al rival',
    '¿Cómo arrollar al enemigo?', 'La estrategia es muy formidable', 'Formidable unit'])
def test_uso_ordinario(texto):
    assert not g.conceptos(texto)
    assert 'overwhelm' not in rag.terminos(texto)


@pytest.mark.parametrize('alias',['Arrollar','Abrumar'])
def test_alias(alias):
    datos=d.datos('Mi unidad no tiene '+alias,[],[])
    assert datos['alias_no_oficiales']=={alias.lower():'Formidable'}
    assert datos['conceptos']=={'SWU:9.0:K-006':['Formidable','Overwhelm']}


def test_cara_sin_asumir_estado():
    carta=dict(origen='catalogo_swu',contenido={'textos':{'reverso':{'texto':'Formidable'}}})
    assert g.conceptos('¿Y si se despliega?',[carta])==g.conceptos('With Overwhelm')
    assert not g.conceptos('¿Y si se despliega?')


@pytest.mark.parametrize('campo,valor',[('carta','http://otro'),('regla','7.5.8'),('id','K-004'),('es','Tesón')])
def test_fuente_invalida(campo,valor):
    datos=json.loads((Path(g.__file__).parent/'datos/glosario_swu.json').read_text('utf8'))
    datos['conceptos'][0][campo]=valor
    with pytest.raises(ValueError):
        g.indice(datos)


def test_chat_formidable(monkeypatch):
    pregunta='Si una unidad con Formidable ataca a una unidad rival y con un On Attack remata a la unidad defensora antes de daños, los daños de la unidad con Formidable pasan a base o se pierden?'
    llamadas=[]
    def pedir(cliente,tipo,prompt,datos,*args):
        llamadas.append(tipo)
        assert datos['conceptos']=={'SWU:9.0:K-006':['Formidable','Overwhelm']}
        if tipo=='Generación SWU':
            return dict(estado='resolver',veredicto='otro',conclusion='Pasan a la base.',
                        fundamentos=[dict(texto='Formidable (Overwhelm).',fuentes=['F1'])],calculos=[])
        return dict(estado='ok',detalle='',fallos=[],inversion=False)
    def vectores(textos):
        assert textos[0].startswith(pregunta) and 'Formidable=Overwhelm' in textos[0]
        return [[1.]]
    class DB:
        def ejecutar(self,q,p):
            if 'SELECT id::text' in q:
                return [('doc','huella')]
            assert 'overwhelm' in p[1]
            return [('1','directo','1','Doc','1',1,31,31,'Título','7.5.7',[{'pagina':31}],'Overwhelm',.2,.03,'evidencia',.2)]
    monkeypatch.setenv('RAG_MODO_STAR_WARS_UNLIMITED','v2')
    motor=crag.ReglasCRAG(cliente=object(),db=DB())
    monkeypatch.setattr(motor,'_embeddings',vectores)
    monkeypatch.setattr(crag.config,'MIN_FRAGMENTOS_VALIDOS',1)
    monkeypatch.setattr(motor,'_evaluar',lambda q,rs:rs)
    monkeypatch.setattr(d,'pedir',pedir)
    s,_=servicios_falsos(juegos=lambda:[crag.SWU],
        decisiones=[dict(ruta='reglas',juego=crag.SWU,origen='modelo')],
        reglas=motor.consultar,validar_swu=lambda *args:d.validar(None,*args))
    salida=construir_grafo(s,InMemorySaver()).invoke({'pregunta':pregunta},
        {'configurable':{'thread_id':'local-formidable'}})
    assert salida['validacion_respuesta']=='respaldada',salida.get('respuesta')
    assert llamadas==['Generación SWU','Validación SWU']


@pytest.mark.parametrize('texto',['No tengo Formidable', 'Does it have Overwhelm?',
    'Is Formidable the same as Overwhelm?', '¿Qué es Formidable?'])
def test_variaciones(texto):
    assert g.conceptos(texto)==g.conceptos('Formidable')


def test_confusion_arrollar():
    informe={}
    error=d.revisar(None,'Con Formidable', 'Tiene la habilidad de Arrollar.',
                    [dict(contenido='Overwhelm',fuente={})],[],{},informe=informe)
    assert error and informe['fallos']==['habilidad']


@pytest.mark.parametrize('texto', ['En SWU, ¿Abrumar y Formidable son dos nombres para Overwhelm?',
                                  'In SWU, is Formidable the same as Overwhelm?'])
def test_solo_equivalencia(texto):
    s,_ = servicios_falsos(juegos=lambda:[crag.SWU], decisiones=[])
    r = construir_grafo(s,InMemorySaver()).invoke({'pregunta':texto},
        {'configurable':{'thread_id':'equivalencia'}})
    assert r['ruta']=='glosario'
    assert all(t in r['respuesta'] for t in ('Formidable','Overwhelm','7.5.7'))
    if 'Abrumar' in texto:
        assert 'no oficiales' in r['respuesta']


@pytest.mark.parametrize('texto', ['En SWU, ¿Formidable es lo mismo que Tesón?',
    'En SWU, ¿Abrumar es lo mismo que Overwhelm cuando ataco?',
    'En SWU, la carta Formidable es lo mismo que Overwhelm',
    'En SWU, sin Formidable', 'En Magic, Arrollar = Overwhelm', 'Formidable = Overwhelm'])
def test_no_atajo(texto):
    assert g.equivalencia(texto) is None


def test_teson_mecanica():
    from router_mixto import mecanica_swu
    q='En SWU, con Tesón y 2 daños, ¿qué fuerza tiene una unidad de fuerza impresa 3 sin otros efectos?'
    assert mecanica_swu(q)
    assert not mecanica_swu(q.replace('una unidad','Darth Vader SOR-010'))
    assert not mecanica_swu('En SWU, dame la ficha de Tesón')
