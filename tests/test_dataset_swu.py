"""Solo se emplea el ensayo. La prueba reservada se comprueba por separado."""
import json
import sys

import pytest

from scripts import dataset_swu as ds


def test_ensayo_congelado():
    casos = ds.cargar()
    assert len(casos) == 8
    assert sum(len(c['turnos']) for c in casos) == 9
    assert len(ds.referencias(casos)) == 5


def test_exporta_solo_mensajes_del_usuario_en_orden(tmp_path, monkeypatch):
    archivo = tmp_path / 'entradas.jsonl'
    monkeypatch.setattr(sys, 'argv', ['dataset_swu.py', '--entradas', str(archivo)])
    ds.main()
    entradas = [json.loads(linea) for linea in archivo.read_text(encoding='utf-8').splitlines()]
    assert entradas == [{'id': c['id'], 'turnos': c['turnos']} for c in ds.cargar()]
    with pytest.raises(FileExistsError):
        ds.main()


def test_no_admite_reescribir_la_respuesta_o_repetir_preguntas():
    casos = ds.cargar()
    casos[0]['esperado']['conclusion'] = 'Modificada tras ver el resultado'
    with pytest.raises(ValueError, match='congelada'):
        ds.validar(casos, 'D')
    casos[1]['turnos'] = [casos[0]['turnos'][0].upper()]
    with pytest.raises(ValueError, match='repetido'):
        ds.validar(casos, 'D')


def test_detecta_reutilizacion_entre_grupos():
    uno, otro = ds.cargar()[2:4]
    ds.comprobar_separacion([uno], [otro])
    for campo, patron in [('familia','Familias'), ('turnos','Turnos'), ('esperado','Cartas')]:
        with pytest.raises(ValueError, match=patron):
            ds.comprobar_separacion([uno], [dict(otro, **{campo:uno[campo]})])


def test_rechaza_pagina_fuera_del_reglamento():
    casos = ds.cargar()
    casos[0]['esperado']['reglas'][0]['pagina'] = 999
    with pytest.raises(ValueError, match='referencia'):
        ds.validar(casos, 'D')
