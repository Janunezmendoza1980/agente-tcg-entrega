"""Pruebas de latencia, integridad de las evidencias y separación de usuarios."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from types import SimpleNamespace
import json
import pytest

import clientes
import cliente_mcp_banlist as mcp
import dictamen_swu
import reglas_crag as crag
import sesion_mcp
from latencia import CachePublica, avisar, anticipar, progreso
from router_mixto import decidir_por_reglas


@pytest.mark.parametrize('texto', ['¿Qué hace Darth Vader SOR-087?', 'SWU: cuánto cuesta SOR-087',
                                    'En SWU, ¿qué aspectos tiene SOR-087?'])
def test_ficha_local_preserva_identidad(texto):
    d=decidir_por_reglas(texto,[crag.SWU])
    assert d['solo_ficha'] and d['cartas_swu'][0] in ('Darth Vader SOR-087','SOR-087')
    assert decidir_por_reglas(texto,[]) is None


def test_restriccion_explicita():
    d=decidir_por_reglas('En SWU, ¿está baneada Triple Dark Raid en Premier?', [crag.SWU])
    assert (d['ruta'],d['carta'],d['formato'])==('banlist','Triple Dark Raid','Premier')
    assert decidir_por_reglas('En SWU, ¿está banead Triple Dark Raid en Premier?', [crag.SWU]) is None


def test_aclaracion_de_combate_antes_de_validar(monkeypatch):
    duda = 'Mi unidad ataca. ¿Sobrevive el defensor?'
    pregunta = '¿Cuál es la fuerza final del atacante y la vida impresa del defensor?'
    def pedir(cliente, tipo, instrucciones, datos, esquema, limite):
        if tipo == 'Generación SWU':
            return dict(estado='aclarar', conclusion=pregunta)
        assert tipo == 'Validación SWU' and 'daño acumulado' in datos['respuesta']
        return dict(estado='ok',fallos=[],inversion=False, detalle='')
    monkeypatch.setattr(dictamen_swu, 'pedir', pedir)
    prueba = [dict(contenido='Regla', fuente=dict(documento='Doc', paginas='1'))]
    texto, control = dictamen_swu.generar(None, duda, prueba, [])
    assert 'daño acumulado' in texto
    assert dictamen_swu.validar(None, duda, texto, prueba, [], control) == (texto, 'respaldada')
    assert dictamen_swu.generar(None, duda, prueba, [dict(origen='imagen_usuario',contenido={})])[0] == '**'+pregunta+'**'
    for entrada in (duda+' Le quedan 3 de vida.', duda+' Ya tiene 2 daños.', '¿Cuánto cuesta?'):
        assert dictamen_swu.precisar_vida(entrada, pregunta) == pregunta
    completa = '¿Qué vida restante tiene el defensor?'
    assert dictamen_swu.precisar_vida(duda, completa) == completa


@pytest.mark.parametrize('texto', ['¿Qué hace SOR-087 con SOR-010?', '¿Qué hace SOR-087 al atacar?',
    '¿Qué hace SOR-087 si lo juego?', '¿Qué hace Darth Vader?', '¿Qué hace SOR-087 en Magic?',
    '¿Qué hace SOR-087?\n[imagen]', '¿Qué hace SOR-087 y qué otro efecto tiene?'])
def test_no_atajar_interacciones(texto):
    assert decidir_por_reglas(texto,[crag.SWU]) is None


def test_fichas_copia_y_control_de_conflictos(monkeypatch):
    calls=[]
    def llamar(nombre,args):
        calls.append(args)
        return dict(fichas={'x':dict(carta_id='x',codigo_ref='SOR-087',textos={'frente':'a'})},
                    resultados=[dict(estado='identificada',carta_id='x',total=1)])
    monkeypatch.setattr(mcp,'llamar',llamar)
    monkeypatch.setattr(mcp,'_fichas',CachePublica(2,30))
    mcp.consultar_cartas_swu(['SOR-087'])['fichas']['x']['textos'].clear()
    assert mcp.consultar_cartas_swu(['SOR-087'])['fichas']['x']['textos']=={'frente':'a'}
    assert len(calls)==1
    mcp.consultar_cartas_swu(['Otro título (SOR-087)'])
    mcp.consultar_cartas_swu(['SOR-087'], idioma='en')
    mcp.consultar_cartas_swu(['SOR-087'], detalle='notas')
    mcp.consultar_cartas_swu(['SOR-087','SOR-087'])
    assert len(calls)==5


def test_expiracion_y_capacidad():
    reloj=[0]
    c=CachePublica(2,10,lambda:reloj[0])
    c.guardar(1,'uno')
    c.guardar(2,'dos')
    assert c.obtener(1)=='uno'
    c.guardar(3,'tres')
    assert c.obtener(2) is None
    reloj[0]=10
    assert c.obtener(1) is None
    c.limpiar()
    assert c.obtener(3) is None


def test_no_compartir_emb_ligados_a_usuarios(monkeypatch):
    motor=crag.ReglasCRAG(cliente=object(),db=object())
    monkeypatch.setattr(crag.config,'USAR_VERTEX',False)
    llamadas=[]
    def embed(*a,**k):
        llamadas.append(1)
        return SimpleNamespace(embeddings=[SimpleNamespace(values=[1.,2.])])
    monkeypatch.setattr(crag,'llamar_gemini',embed)
    publicas=next(iter(crag.PUBLICAS))
    for _ in range(2):
        motor._embeddings([publicas])
        motor._embeddings(['consulta privada'])
    assert len(llamadas)==3
    assert crag._memoria_turno.get() is None


def test_mcp_concurrente_un_solo_servidor(monkeypatch):
    inicios=[]
    @asynccontextmanager
    async def canal(params):
        inicios.append(1)
        yield (None,None)
    class Sesion:
        async def initialize(self): pass
        async def call_tool(self,nombre,datos): return datos
    @asynccontextmanager
    async def sesion(*a):
        yield Sesion()
    monkeypatch.setattr(sesion_mcp,'stdio_client',canal)
    monkeypatch.setattr(sesion_mcp,'ClientSession',sesion)
    s=sesion_mcp.SesionLocal()
    try:
        with ThreadPoolExecutor(4) as pool:
            valores=list(pool.map(lambda i:s.consultar(None,'test',i,3),range(12)))
        assert valores==list(range(12)) and len(inicios)==1
    finally:
        s.cerrar()
    assert not s._hilo.is_alive()


def test_progreso_no_se_cruza():
    def llamada(i):
        salida=[]
        token=avisar.set(salida.append)
        try:
            anticipar(progreso,str(i)).result()
            return salida
        finally:
            avisar.reset(token)
    with ThreadPoolExecutor(3) as pool:
        assert list(pool.map(llamada,range(6)))==[[str(i)] for i in range(6)]


def test_reintento_conserva_plazo_original(monkeypatch):
    monkeypatch.setattr(clientes.config,'USAR_VERTEX',True)
    monkeypatch.setattr(clientes.consumo,'registrar_respuesta',lambda *a:None)
    limites=[]
    def ejecutar():
        limites.append(clientes.limite_inicial(8))
        if len(limites)==1:
            raise TimeoutError()
        return SimpleNamespace()
    clientes.llamar_gemini('Router',ejecutar,max_intentos=2,dormir=lambda _:None)
    assert limites[0].timeout==8000 and limites[1] is None
    assert clientes.limite_inicial(8).timeout==8000


def fragmento():
    return dict(juego=crag.SWU, documento_id='1',numero_chunk=1,nombre_documento='Doc',
                pagina_inicio=1,pagina_fin=1,distancia=.25,contenido='Texto de regla')


@pytest.mark.parametrize('datos,suficiente',[
    ({'relevantes':[1],'suficiente':True},True),
    ({'relevantes':[1]},False),({'relevantes':[],'suficiente':True},False),
    ({'relevantes':[2],'suficiente':True},False),({'relevantes':[1],'suficiente':'true'},False),
    ({'relevantes':[True],'suficiente':True},False),({},False)])
def test_suficiencia_estricta(monkeypatch,datos,suficiente):
    motor=crag.ReglasCRAG(cliente=object(),db=object())
    monkeypatch.setattr(crag,'llamar_gemini',lambda *a,**k:SimpleNamespace(text=json.dumps(datos)))
    assert motor._evaluar('pregunta',[fragmento()]).suficiente is suficiente


@pytest.mark.parametrize('basta,laguna,extra',[(True,False,0),(True,True,1),(False,False,1)])
def test_crag_recupera_ante_duda(monkeypatch,basta,laguna,extra):
    motor=crag.ReglasCRAG(cliente=object(),db=object())
    consultas=[]
    llamadas=[]
    lote=crag.Evaluacion([fragmento()])
    lote.suficiente=basta
    monkeypatch.setattr(motor,'_embeddings',lambda x:[[1]])
    monkeypatch.setattr(motor,'_buscar',lambda *a,**k:lote)
    monkeypatch.setattr(motor,'_evaluar',lambda *a:lote)
    monkeypatch.setattr(motor,'_reformular',lambda *a:consultas.append(1) or ['otra'])
    def generar(*a):
        llamadas.append(1)
        return (None if laguna and len(llamadas)==1 else 'respuesta',{})
    monkeypatch.setattr(dictamen_swu,'generar',generar)
    r=motor.consultar('duda',crag.SWU)
    assert r.respuesta=='respuesta' and r.fragmentos and r.control_swu is not None
    assert len(consultas)==extra


def test_compactar_conserva_notas_y_caras():
    c=dict(origen='catalogo_swu',contenido=dict(tipo='Leader',caras={'anverso':{},'reverso':{}},
           notas=[{'texto':'aclaración','nota_id':'123'}],textos={'reverso':{'texto':'corregido'}}))
    d=dictamen_swu.datos('duda',[],[c])['fichas'][0]
    assert len(d['caras'])==2 and d['notas']==[{'texto':'aclaración'}]
    assert d['textos']==c['contenido']['textos'] and 'nota_id' in c['contenido']['notas'][0]
