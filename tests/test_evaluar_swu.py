from types import SimpleNamespace as NS

import pytest

from scripts import evaluar_swu as ev
from scripts import verificar_swu as ver


class Cliente:
    def __init__(self):
        self.items = []

    def get_dataset(self, nombre):
        assert nombre == 'swu-ensayo-v1'
        return self

    def create_dataset_item(self, **datos):
        self.items.append(NS(**datos))


def test_sincronizacion_solo_ensayo_y_sin_sobrescribir():
    c = Cliente()
    ev.sincronizar(c)
    ev.sincronizar(c)
    assert len(c.items) == 8
    assert {x.input['id'] for x in c.items} == {f'D00{i}' for i in range(1,9)}
    assert all(set(x.input) == {'id','turnos'} for x in c.items)
    c.items[0].expected_output = {'alterado':True}
    with pytest.raises(ValueError, match='Diferencia'):
        ev.sincronizar(c)
    c.items.append(NS(id='ajeno'))
    c.items.reverse()
    with pytest.raises(ValueError, match='ajeno'):
        ev.sincronizar(c)


def simular(monkeypatch, fn):
    monkeypatch.setattr(ev, 'servicios_reales', object)
    monkeypatch.setattr(ev, 'construir_grafo', lambda s, memoria: memoria)
    monkeypatch.setattr(ev, 'invocar', fn)


def test_seguimiento_aislado_y_sin_pistas(monkeypatch):
    vistas = []
    def responder(g, entrada, cfg):
        vistas.append((g, cfg['configurable']['thread_id'], entrada))
        return dict(respuesta='ok')
    simular(monkeypatch, responder)
    ev.conversar(['uno','dos'])
    ev.conversar(['otro'])
    assert vistas[0][:2] == vistas[1][:2]
    assert vistas[1][0] is not vistas[2][0] and vistas[1][1] != vistas[2][1]
    assert [t for _,_,t in vistas] == [
        dict(pregunta=p,ruta_audio=None,rutas_imagenes=[],quiere_voz=False) for p in ['uno','dos','otro']]


def test_aclaracion_no_elige_ni_pierde_opciones(monkeypatch):
    peticion = {'tipo':'elegir_swu', 'mensaje':'¿Cuál?',
                'opciones':[dict(codigo=c, imagenes='sin exportar') for c in ['TWI-004','TS26-014']]}
    simular(monkeypatch, lambda *args: {'__interrupt__':[NS(value=peticion)]})
    salida = ev.conversar(['Yoda','siguiente'])
    assert len(salida['turnos']) == 1
    assert salida['turnos'][0]['respuesta'] == '¿Cuál?'
    assert 'imagenes' not in str(salida)
    scores = ev.indicadores(output=salida, expected_output=ev.ds.cargar()[6]['esperado'])
    assert {e.name:e.value for e in scores if e.name != 'swu_segundos'} == {'swu_opciones':1,'swu_salida':0}


def test_pagina_y_cartas_se_miden_en_el_ultimo_turno():
    esperado = ev.ds.cargar()[5]['esperado']
    turno = dict(respuesta='ok', fuentes=[dict(documento=ev.REGLAMENTO,paginas='10-12')], cartas=['SOR-096'])
    def calcular(t):
        salida = dict(turnos=[turno,t], segundos=2, turnos_previstos=2)
        return {s.name:s.value for s in ev.indicadores(output=salida, expected_output=esperado)}
    assert calcular(turno)['swu_pagina'] == 1
    vacio = calcular(dict(respuesta='otra', fuentes=[dict(documento='otro',paginas='11')]))
    assert vacio['swu_pagina'] == vacio['swu_fichas'] == 0


def test_error_no_exporta_detalles_y_no_continua(monkeypatch):
    def fallo(*args):
        raise RuntimeError('detalle privado')
    simular(monkeypatch, fallo)
    salida = ev.conversar(['a','b'])
    assert len(salida['turnos']) == 1
    assert salida['turnos'][0]['error_tipo'] == 'RuntimeError'
    assert 'privado' not in str(salida)


def test_verificacion_no_convierte_falta_de_precio_en_gratis():
    llamada = dict(paso='Embedding x1', modelo='modelo', entrada=17, salida=0)
    obs = NS(type='EMBEDDING', name='Embedding x1', model='modelo', level='DEFAULT',
             usage_details={'input':17,'output':0}, total_cost=None)
    def consulta(**kw):
        if not kw['cursor']:
            return NS(meta=NS(cursor='p2'), data=[])
        return NS(meta=NS(cursor=None), data=[obs])
    cliente = NS(api=NS(observations=NS(get_many=consulta)))
    datos = dict(turnos=[dict(llamadas=[llamada])])
    uso = ver.uso(cliente, 'abc', None, datos)
    assert uso['modelos']['modelo']['sin_precio'] == 1
    assert uso['modelos']['modelo']['usd_langfuse'] is None
    llamada['entrada'] += 1
    with pytest.raises(ValueError, match='Difieren'):
        ver.uso(cliente, 'abc', None, datos)


def test_revision_vinculada_al_experimento_y_sin_duplicar():
    enviadas = []
    cliente = NS(create_score=lambda **kw:enviadas.append(kw), flush=lambda:None)
    fila = dict(traza='tr', observacion='obs', medidas={})
    informe = dict(experimento='x', casos={'D001':fila})
    rev = dict(experimento='y', casos={'D001':['parcial','Falta un dato.']})
    with pytest.raises(ValueError, match='otra ejecución'):
        ver.publicar_revision(cliente, informe, rev)
    rev['experimento'] = 'x'
    assert ver.publicar_revision(cliente, informe, rev) == 1
    assert enviadas[0]['value'] == 0 and enviadas[0]['observation_id'] == 'obs'
    fila['medidas'][ver.REVISION] = 0
    assert ver.publicar_revision(cliente, informe, rev) == 0
