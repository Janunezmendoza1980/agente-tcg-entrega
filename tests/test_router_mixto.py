"""El router resuelve patrones completos y delega el resto al modelo."""

import json
from types import SimpleNamespace

import pytest
from langgraph.checkpoint.memory import InMemorySaver

import servicios
from conftest import servicios_falsos
from grafo import construir_grafo
from router_mixto import decidir_por_reglas, validar_decision_modelo

JUEGOS = ['magic_the_gathering', 'star_wars_unlimited', 'disney_lorcana']


@pytest.mark.parametrize('texto,ruta,juego', [
    ('¡Hola!', 'directo', None),
    ('¿Cómo se gana una partida en Magic?', 'reglas', 'magic_the_gathering'),
    ('¿Qué cartas están baneadas en Magic?', 'banlist', 'magic_the_gathering'),
    ('Lista de cartas prohibidas de Star Wars Unlimited', 'banlist', 'star_wars_unlimited'),
])
def test_patrones_claros(texto, ruta, juego):
    decision = decidir_por_reglas(texto, JUEGOS)
    assert decision['ruta'] == ruta
    assert decision.get('juego') == juego
    assert decision['origen'] == 'reglas'


@pytest.mark.parametrize('texto', [
    'No investigues en la web, ¿qué reglas hay?',
    '¿Está prohibida The One Ring en Modern de Magic?',
    '¿Cómo se gana una partida en Magic y en Lorcana?',
    'Hola, ¿cómo se gana en Magic?',
    '[DESCRIPCIÓN DE LAS IMÁGENES ADJUNTAS]\nhola',
    '¿Cómo se gana en Digimon?',
])
def test_casos_no_seguros_se_delegan(texto):
    assert decidir_por_reglas(texto, JUEGOS) is None


def test_regla_no_llama_modelo_y_fallback_si(monkeypatch):
    monkeypatch.setattr(servicios, 'cliente_general', lambda: object())
    llamadas = []
    def modelo(*args, **kwargs):
        llamadas.append(1)
        return SimpleNamespace(text=json.dumps({'ruta': 'banlist', 'juego': 'magic_the_gathering',
                                                'carta': 'The One Ring', 'formato': 'Modern'}))
    monkeypatch.setattr(servicios, 'llamar_gemini', modelo)
    s = servicios.servicios_reales()
    assert s.decidir('hola', [], JUEGOS)['origen'] == 'reglas'
    assert llamadas == []
    result = s.decidir('¿Está prohibida The One Ring en Modern?', [], JUEGOS)
    assert result['ruta'] == 'banlist' and result['carta'] == 'The One Ring'
    assert result['origen'] == 'modelo' and len(llamadas) == 1


@pytest.mark.parametrize('dato', [None, [], {}, {'ruta': 'inventada'}, {'ruta': 5}])
def test_respuesta_invalida_pide_aclaracion(dato):
    assert validar_decision_modelo(dato, JUEGOS)['ruta'] == 'aclarar'


def test_argumentos_del_modelo_se_limitan_a_juegos_conocidos():
    dato = validar_decision_modelo({'ruta': 'banlist', 'juego': 'falso'}, JUEGOS)
    assert dato['ruta'] == 'aclarar'
    dato = validar_decision_modelo({'ruta': 'banlist', 'juego': None, 'carta': 3, 'formato': 'x' * 81}, JUEGOS)
    assert dato['ruta'] == 'aclarar'


def test_error_del_modelo_pide_aclaracion_sin_respuesta_directa(monkeypatch):
    monkeypatch.setattr(servicios, 'cliente_general', lambda: object())
    def fallo(*args, **kwargs):
        raise RuntimeError('proveedor no disponible')
    monkeypatch.setattr(servicios, 'llamar_gemini', fallo)
    real = servicios.servicios_reales()
    decision = real.decidir('¿Qué ocurre con esta carta?', [], JUEGOS)
    assert decision['ruta'] == 'aclarar'
    fake, reg = servicios_falsos(decisiones=[decision])
    g = construir_grafo(fake, InMemorySaver())
    result = g.invoke({'pregunta': '¿Qué ocurre con esta carta?', 'rutas_imagenes': [],
                       'ruta_audio': None, 'quiere_voz': False},
                      {'configurable': {'thread_id': 'test'}})
    assert result['origen_router'] == 'error_modelo'
    assert 'reformular' in result['respuesta']
    assert not reg.reglas
