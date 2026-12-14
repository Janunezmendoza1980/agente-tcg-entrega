"""La terminal guarda los adjuntos y pasa las imágenes al grafo."""

from contextlib import contextmanager
import builtins
import sys

import adjuntos_cli
import cli
import config


def test_cli_guarda_imagen_audio_y_voz(monkeypatch, tmp_path):
    guardados = []
    entradas = []
    class Repo:
        def __init__(self, _): pass
        def guardar(self, hilo, ruta, tipo):
            guardados.append((hilo, ruta, tipo))
            return 'archivo-prueba'
    @contextmanager
    def memoria_falsa():
        yield object()
    def turno_falso(grafo, cfg, entrada):
        entradas.append(entrada)
        return {'respuesta': 'ok', 'ruta_audio_salida': 'voz.wav'}
    comandos = iter(['/imagen carta.png', '/audio entrada.wav', '¿Qué carta es?', '/salir'])
    monkeypatch.setattr(builtins, 'input', lambda _: next(comandos))
    monkeypatch.setattr(sys, 'argv', ['cli.py', '--hilo', 'prueba'])
    monkeypatch.setattr(config, 'MEMORIA_BACKEND', 'postgres')
    monkeypatch.setattr(config, 'MEMORIA_DATABASE_URL', 'sin-red')
    monkeypatch.setattr(config, 'RUTA_CHECKPOINTS', tmp_path / 'estado' / 'cp.sqlite')
    monkeypatch.setattr(adjuntos_cli, 'RepositorioAdjuntosCLI', Repo)
    monkeypatch.setattr(cli, 'abrir_memoria', memoria_falsa)
    monkeypatch.setattr(cli, 'servicios_reales', lambda: object())
    monkeypatch.setattr(cli, 'construir_grafo', lambda *_args, **_kw: object())
    monkeypatch.setattr(cli, 'turno', turno_falso)
    assert cli.main() == 0
    assert entradas[0]['rutas_imagenes'] == ['carta.png']
    assert [r[2] for r in guardados] == ['imagen', 'audio_entrada', 'audio_salida']
