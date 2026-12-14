"""La respuesta se comprueba antes de mostrarla o sintetizarla."""

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from conftest import servicios_falsos
from grafo import construir_grafo
from modelos import ResultadoReglas
import servicios
import clientes
from types import SimpleNamespace


def ejecutar(servicios, voz=False):
    grafo = construir_grafo(servicios, InMemorySaver())
    return grafo.invoke({'pregunta': '¿Cuál es la regla?', 'rutas_imagenes': [],
                         'ruta_audio': None, 'quiere_voz': voz},
                        {'configurable': {'thread_id': 'validacion'}})


def test_valida_con_los_fragmentos_antes_de_mostrar():
    llamadas = []
    def validar(pregunta, respuesta, fragmentos):
        llamadas.append((pregunta, respuesta, fragmentos))
        return True
    s, _ = servicios_falsos(decisiones=[{'ruta': 'reglas'}], validar_respuesta=validar)
    resultado = ejecutar(s)
    assert resultado['respuesta'] == 'Respuesta de reglas.'
    assert resultado['validacion_respuesta'] == 'respaldada'
    assert llamadas[0][2][0]['contenido'] == 'Regla de prueba.'
    assert resultado['fragmentos_validacion'] == []


@pytest.mark.parametrize('validador,estado', [
    (lambda *_: False, 'no_respaldada'),
    (lambda *_: 'true', 'no_respaldada'),
    (lambda *_: (_ for _ in ()).throw(RuntimeError('fallo')), 'error'),
])
def test_respuesta_no_verificada_no_se_muestra_ni_va_a_voz(validador, estado):
    textos = []
    def resumir(texto):
        textos.append(texto)
        return 'Respuesta segura.'
    s, _ = servicios_falsos(decisiones=[{'ruta': 'reglas'}], validar_respuesta=validador, resumir=resumir)
    resultado = ejecutar(s, voz=True)
    if estado == 'error':
        assert 'problema técnico' in resultado['respuesta']
    else:
        assert 'No he podido verificar' in resultado['respuesta']
    assert 'Respuesta de reglas.' not in resultado['respuesta']
    assert resultado['validacion_respuesta'] == estado
    assert resultado['fuentes'] == []
    assert textos and all('Respuesta de reglas.' not in texto for texto in textos)


def test_sin_evidencia_no_inventa_validacion():
    s, _ = servicios_falsos(decisiones=[{'ruta': 'reglas'}],
        reglas=lambda *_: ResultadoReglas('insuficiente', respuesta='No hay evidencia.'),
        validar_respuesta=lambda *_: pytest.fail('No debe invocar el validador'))
    resultado = ejecutar(s)
    assert resultado['validacion_respuesta'] == 'omitida'
    assert resultado['respuesta'].startswith('No hay evidencia.')


def test_fragmentos_ausentes_impiden_presentar_una_respuesta():
    s, _ = servicios_falsos(decisiones=[{'ruta': 'reglas'}],
        reglas=lambda *_: ResultadoReglas('suficiente', respuesta='Afirmación sin fragmentos.'))
    resultado = ejecutar(s)
    assert resultado['validacion_respuesta'] == 'no_respaldada'
    assert 'Afirmación sin fragmentos.' not in resultado['respuesta']


@pytest.mark.parametrize('texto', ['{}', '{"respaldada":"true"}', 'no es json', ''])
def test_salida_invalida_del_modelo_no_se_acepta(monkeypatch, texto):
    monkeypatch.setattr(servicios, 'cliente_general', lambda: object())
    monkeypatch.setattr(servicios, 'llamar_gemini', lambda *args, **kwargs: SimpleNamespace(text=texto))
    validar = servicios.servicios_reales().validar_respuesta
    with pytest.raises(ValueError):
        validar('pregunta', 'respuesta', [{'contenido': 'fragmento'}])


@pytest.mark.parametrize('codigo,fallos,esperado', [(504, 1, True), (504, 2, False), (429, 1, False)])
def test_validador_reintenta_solo_fallos_transitorios(monkeypatch, codigo, fallos, esperado):
    class FalloHTTP(Exception):
        code = codigo
    llamadas = []
    def generar(**kwargs):
        llamadas.append(1)
        if len(llamadas) <= fallos:
            raise FalloHTTP()
        return SimpleNamespace(text='{"respaldada": true}')
    monkeypatch.setattr(servicios, 'cliente_general', lambda: SimpleNamespace(models=SimpleNamespace(generate_content=generar)))
    monkeypatch.setattr(clientes.consumo, 'registrar_respuesta', lambda *args: None)
    monkeypatch.setattr(servicios, 'llamar_gemini',
                        lambda *args, **kwargs: clientes.llamar_gemini(*args, **kwargs, dormir=lambda _: None))
    validar = servicios.servicios_reales().validar_respuesta
    if esperado:
        assert validar('pregunta', 'respuesta', [{'contenido': 'fragmento'}]) is True
    else:
        with pytest.raises(FalloHTTP):
            validar('pregunta', 'respuesta', [{'contenido': 'fragmento'}])
    assert len(llamadas) == (2 if codigo == 504 else 1)
