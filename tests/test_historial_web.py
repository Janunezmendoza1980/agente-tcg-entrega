"""Persistencia de la interfaz sin usar servicios externos."""

from contextlib import contextmanager
from datetime import datetime
from io import BytesIO
import uuid
import wave

import pytest
import streamlit as st
from PIL import Image
from langgraph.checkpoint.memory import InMemorySaver
from streamlit.testing.v1 import AppTest

import config
import historial_web
import memoria
import servicios
from conftest import servicios_falsos


def test_identificadores_invalidos_se_rechazan():
    for valor in ('../../etc/passwd', 'web-incorrecto', None):
        with pytest.raises(ValueError):
            historial_web.validar_id(valor)
    historial_web.validar_id('web-' + str(uuid.uuid4()))


def test_referencias_y_formatos_de_archivos():
    imagen = historial_web.crear_adjunto('carta.png', b'archivo-imagen', 'imagen')
    audio = historial_web.crear_adjunto('respuesta.wav', b'archivo-audio', 'audio_salida')
    assert imagen['mime'] == 'image/png' and audio['mime'] == 'audio/wav'
    assert historial_web.id_de_referencia(historial_web.referencia_adjunto(imagen)) == imagen['id']
    assert historial_web.id_de_referencia('dbasset:../../ruta') is None
    with pytest.raises(ValueError):
        historial_web.crear_adjunto('carta.exe', b'datos', 'imagen')
    with pytest.raises(ValueError):
        historial_web.crear_adjunto('audio.wav', b'', 'audio_entrada')


@pytest.mark.parametrize('modo', ['local', 'oidc'])
def test_web_carga_archivos_referenciados_desde_repositorio(tmp_path, monkeypatch, modo):
    import acceso
    hilo = 'web-' + str(uuid.uuid4())
    buffer_imagen = BytesIO()
    Image.new('RGB', (2, 2), 'red').save(buffer_imagen, format='PNG')
    buffer_audio = BytesIO()
    with wave.open(buffer_audio, 'wb') as wav:
        wav.setnchannels(1); wav.setsampwidth(2); wav.setframerate(8000); wav.writeframes(b'\x00\x00' * 8)
    img = historial_web.crear_adjunto('carta.png', buffer_imagen.getvalue(), 'imagen')
    audio = historial_web.crear_adjunto('voz.wav', buffer_audio.getvalue(), 'audio_salida')
    solicitudes = []
    class Repo:
        def __init__(self, *_): pass
        def cerrar(self): pass
        def listar(self): return [{'thread_id': hilo, 'titulo': 'Prueba',
                                   'created_at': '2026-01-01', 'updated_at': '2026-01-01'}]
        def leer(self, thread_id):
            return [{'role': 'user', 'content': 'mira', 'imagenes': [historial_web.referencia_adjunto(img)]},
                    {'role': 'assistant', 'content': 'listo', 'ruta_audio_salida': historial_web.referencia_adjunto(audio)}]
        def pertenece(self, thread_id): return thread_id == hilo
        def leer_adjunto(self, thread_id, ref):
            solicitudes.append((thread_id, ref))
            return img if ref == historial_web.referencia_adjunto(img) else audio
    @contextmanager
    def memoria_falsa():
        yield InMemorySaver()
    monkeypatch.setattr(config, 'MEMORIA_BACKEND', 'postgres')
    monkeypatch.setenv('APP_AUTH_MODE', modo)
    if modo == 'oidc':
        monkeypatch.setattr(acceso, 'proteger_interfaz', lambda _st: 'usuario-prueba')
        monkeypatch.setattr(acceso, 'propietario_heredado', lambda: 'anterior')
        monkeypatch.setattr('control_tcg.administradores', lambda: {'usuario-prueba'})
        monkeypatch.setattr('control_tcg.registrar', lambda *_: dict(suspendido=False, consentimiento=True))
    monkeypatch.setattr(config, 'MEMORIA_DATABASE_URL', 'sin-red')
    monkeypatch.setattr(config, 'RUTA_CHECKPOINTS', tmp_path / 'estado' / 'cp.sqlite')
    monkeypatch.setattr(historial_web, 'RepositorioWebPostgres', Repo)
    monkeypatch.setattr(memoria, 'abrir_memoria', memoria_falsa)
    s, _ = servicios_falsos()
    monkeypatch.setattr(servicios, 'servicios_reales', lambda: s)
    st.cache_resource.clear()
    app = AppTest.from_file(str(config.RAIZ / 'app.py'), default_timeout=30)
    app.query_params['hilo'] = hilo
    app.run()
    assert not app.exception
    assert (hilo, historial_web.referencia_adjunto(img)) in solicitudes
    assert (hilo, historial_web.referencia_adjunto(audio)) in solicitudes
    if modo == 'oidc':
        valores = [element.value for element in app.markdown]
        assert any('data:image/png;base64,' in valor for valor in valores)
        assert any('data:audio/wav;base64,' in valor for valor in valores)
        assert any(b.key == 'cerrar_sesion' for b in app.button)
    else:
        assert not any(b.key == 'cerrar_sesion' for b in app.button)
    st.cache_resource.clear()


def test_web_reabre_y_elimina_historial_en_backend_postgres_simulado(tmp_path, monkeypatch):
    rows = {}
    class Repo:
        def __init__(self, *_):
            pass
        def cerrar(self):
            pass
        def listar(self):
            return [{k: row[k] for k in ('thread_id', 'titulo', 'created_at', 'updated_at')}
                    for row in rows.values()]
        def leer(self, thread_id):
            historial_web.validar_id(thread_id)
            return list(rows.get(thread_id, {}).get('mensajes', []))
        def pertenece(self, thread_id):
            return thread_id in rows
        def guardar(self, thread_id, mensajes, titulo=None, adjuntos=None):
            historial_web.validar_id(thread_id)
            now = datetime.now().isoformat()
            row = rows.setdefault(thread_id, {'thread_id': thread_id, 'titulo': titulo or 'Nueva conversación',
                                               'created_at': now})
            row.update(mensajes=list(mensajes), updated_at=now)
            if titulo:
                row['titulo'] = titulo
        def eliminar(self, thread_id):
            rows.pop(thread_id, None)
        eliminar_con_memoria = eliminar

    @contextmanager
    def memoria_falsa():
        yield InMemorySaver()

    monkeypatch.setattr(config, 'MEMORIA_BACKEND', 'postgres')
    monkeypatch.setattr(config, 'MEMORIA_DATABASE_URL', 'sin-red')
    monkeypatch.setattr(config, 'RUTA_CHECKPOINTS', tmp_path / 'estado' / 'cp.sqlite')
    monkeypatch.setattr(historial_web, 'RepositorioWebPostgres', Repo)
    monkeypatch.setattr(memoria, 'abrir_memoria', memoria_falsa)
    s, _ = servicios_falsos()
    monkeypatch.setattr(servicios, 'servicios_reales', lambda: s)
    st.cache_resource.clear()


    first = AppTest.from_file(str(config.RAIZ / 'app.py'), default_timeout=30).run()
    first.chat_input[0].set_value('Hola desde una conversación nueva').run()
    assert not first.exception
    thread_id = first.session_state.thread_id
    assert thread_id in rows

    st.cache_resource.clear()
    second = AppTest.from_file(str(config.RAIZ / 'app.py'), default_timeout=30).run()
    assert not second.exception
    assert second.session_state.thread_id == thread_id
    assert second.session_state.mensajes[0]['content'] == 'Hola desde una conversación nueva'
    second.button(key=f'borrar_{thread_id}').click().run()
    second.button(key=f'si_borrar_{thread_id}').click().run()
    assert not second.exception
    assert thread_id not in rows
    st.cache_resource.clear()

def test_url_de_otro_usuario_no_abre_su_conversacion(tmp_path, monkeypatch):
    import acceso
    hilo = 'web-' + str(uuid.uuid4())
    class Repo:
        def __init__(self, _url, propietario, _anterior): self.propietario = propietario
        def cerrar(self): pass
        def listar(self):
            return ([{'thread_id': hilo, 'titulo': 'privado', 'created_at': '2026-01-01', 'updated_at': '2026-01-01'}]
                    if self.propietario == 'alice' else [])
        def leer(self, thread_id): return [{'role': 'user', 'content': 'privado'}] if self.propietario == 'alice' else []
        def pertenece(self, thread_id): return self.propietario == 'alice' and thread_id == hilo
    @contextmanager
    def memoria_falsa(): yield InMemorySaver()
    monkeypatch.setattr(acceso, 'proteger_interfaz', lambda _st: 'bob')
    monkeypatch.setattr(acceso, 'propietario_heredado', lambda: 'alice')
    monkeypatch.setattr(config, 'MEMORIA_BACKEND', 'postgres')
    monkeypatch.setattr(config, 'MEMORIA_DATABASE_URL', 'sin-red')
    monkeypatch.setattr(config, 'RUTA_CHECKPOINTS', tmp_path / 'cp.sqlite')
    monkeypatch.setattr(historial_web, 'RepositorioWebPostgres', Repo)
    monkeypatch.setattr(memoria, 'abrir_memoria', memoria_falsa)
    s, _ = servicios_falsos()
    monkeypatch.setattr(servicios, 'servicios_reales', lambda: s)
    st.cache_resource.clear()
    app = AppTest.from_file(str(config.RAIZ / 'app.py'), default_timeout=30)
    app.query_params['hilo'] = hilo
    app.run()
    assert not app.exception
    assert app.session_state.thread_id != hilo
    assert app.session_state.mensajes == []
    st.cache_resource.clear()
