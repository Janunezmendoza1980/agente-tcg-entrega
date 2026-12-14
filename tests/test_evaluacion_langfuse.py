"""Los indicadores de evaluación no afirman que una respuesta sea correcta."""

from types import SimpleNamespace
from langfuse import Evaluation
from scripts.evaluar_langfuse import evaluar_fuente, evaluar_ruta, serializar_resultado


def test_ruta_se_compara_independientemente_del_texto():
    result = evaluar_ruta(output={'ruta': 'reglas', 'respuesta': 'incorrecta'},
                          expected_output={'ruta': 'reglas'})
    assert result.value == 1
    assert 'no mide exactitud' in result.comment


def test_fuente_solo_comprueba_documento():
    result = evaluar_fuente(output={'fuentes': [{'documento': 'manual.pdf', 'paginas': '99'}]},
                            expected_output={'documento': 'manual.pdf'})
    assert result.value == 1
    assert 'no verifica la página' in result.comment


def test_sin_fuente_esperada_no_se_inventa_puntuacion():
    assert evaluar_fuente(output={'fuentes': []}, expected_output={'ruta': 'banlist'}) == []


def test_serializa_puntuaciones_del_sdk_real():
    item = SimpleNamespace(input={'id': 'x'}, expected_output={'ruta': 'reglas'})
    resultado = SimpleNamespace(item=item, output={'ruta': 'reglas'}, trace_id='abc',
                                evaluations=[Evaluation(name='ruta', value=1)])
    report = serializar_resultado(SimpleNamespace(experiment_url='https://ejemplo.test', item_results=[resultado]))
    assert report['casos'][0]['evaluaciones'][0]['value'] == 1
