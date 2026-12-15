from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command
from conftest import servicios_falsos
from grafo import construir_grafo
import config
import servicios
from modelos import ResultadoReglas

def cfg(): return {'configurable': {'thread_id': 'investigacion-control'}}

def test_sin_configuracion_no_interrumpe_ni_inicia_investigacion():
    s,reg=servicios_falsos(decisiones=[{'ruta':'investigar'}], investigacion_disponible=lambda: False)
    r=construir_grafo(s,InMemorySaver()).invoke({'pregunta':'Investiga en la web este tema'},cfg())
    assert '__interrupt__' not in r and 'desactivada' in r['respuesta']
    assert 'GEMINI_API_KEY' not in r['respuesta'] and not reg.iniciadas
    assert not r.get('interaction_id') and not r.get('investigaciones_lanzadas')

def test_si_se_desactiva_mientras_espera_confirmacion_no_inicia():
    permiso={'activo':True}
    s,reg=servicios_falsos(decisiones=[{'ruta':'investigar'}], investigacion_disponible=lambda:permiso['activo'])
    g=construir_grafo(s,InMemorySaver()); r=g.invoke({'pregunta':'Investiga esto'},cfg())
    assert '__interrupt__' in r
    permiso['activo']=False; r=g.invoke(Command(resume='s'),cfg())
    assert 'desactivada' in r['respuesta'] and not reg.iniciadas

def test_estado_existente_sin_configuracion_no_llama_servicio():
    s,reg=servicios_falsos(investigacion_disponible=lambda:False)
    g=construir_grafo(s,InMemorySaver());g.update_state(cfg(),{'interaction_id':'int-antigua','investigacion_estado':'in_progress'})
    r=g.invoke({'pregunta':'/estado'},cfg())
    assert 'desactivada' in r['respuesta'] and not reg.esperas

def test_capacidad_real_exige_interruptor_y_clave(monkeypatch):
    monkeypatch.setattr(servicios,'cliente_general',lambda:object())
    disponible=servicios.servicios_reales().investigacion_disponible
    for habilitada,clave,esperado in [(False,'clave',False),(True,None,False),(True,'  ',False),(True,'clave',True)]:
        monkeypatch.setattr(config,'DEEP_RESEARCH_ENABLED',habilitada)
        monkeypatch.setattr(config,'GEMINI_API_KEY',clave)
        assert disponible() is esperado

def test_sin_fuentes_no_ofrece_investigacion_si_esta_desactivada():
    s,_=servicios_falsos(decisiones=[{'ruta':'reglas'}], investigacion_disponible=lambda:False,
                        reglas=lambda *_:ResultadoReglas('insuficiente',respuesta='Sin evidencia.'))
    r=construir_grafo(s,InMemorySaver()).invoke({'pregunta':'Consulta de reglas'},cfg())
    assert 'desactivada' in r['respuesta'] and 'pídeme que lo investigue' not in r['respuesta']
