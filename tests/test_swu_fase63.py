"""Regresiones de búsqueda, contexto de pago y atribución de fuentes."""
import json
from types import SimpleNamespace as NS

import pytest

import cartas_swu_db as db
from codigos_swu import separar_referencia
import reglas_crag as crag
import seleccion_swu


@pytest.mark.parametrize('texto,ref,nombre', [
    ('Bail Organa (SOR-094)', 'SOR-094', 'bailorgana'),
    ('sor_176 · Agente de la OSI', 'SOR-176', 'agentedelaosi'),
    ('Bail Organa — Consejero Rebelde [SOR 94]', 'SOR-094', 'bailorganaconsejerorebelde'),
    ('IC27-194 Eres mi única esperanza', 'SOR-246', 'eresmiunicaesperanza'),
    ('ISB Agent (sor-176/252)', 'SOR-176', 'isbagent'),
    ('HMW T02', 'HMW-T002', None),
    ('C-3PO', None, 'c3po'),
])
def test_referencia_mixta(texto, ref, nombre):
    r = db._referencia(texto, 0)
    assert (r['codigo'], r['clave']) == (ref, nombre)


@pytest.mark.parametrize('texto', ['SOR-094 y SOR-176', 'XSHD-123', 'SOR-0940', 'Nombre SOR-094 otro'])
def test_sin_eleccion_implicita(texto):
    assert separar_referencia(texto) == ('', texto)


def test_titulo_incompatible_no_descarga_ficha_ni_fuerza_eleccion():
    entrada = ['Unidad ficticia (SOR-094)']
    fila = dict(pos=0,total=1,exacta=False,carta_id='a',codigo_ref='SOR-094',
                tipo='Unit',coste=1,nombre='Bail Organa',subtitulo='Consejero Rebelde')
    conn = NS(execute=lambda *_: [fila])
    r = db._resolver(conn, [db._referencia(entrada[0],0)], 'es')
    assert r[0]['estado'] == 'incompatible'
    salida = seleccion_swu.buscar({'referencias_swu':entrada, 'origenes_swu':[{}]},
                                   lambda refs: {'resultados':r, 'fichas':{}})
    assert 'no coinciden' in salida['respuesta'] and 'lote_swu' not in salida


def test_citas_por_fragmento():
    fuente = {'documento':'Reglamento','paginas':'12-13'}
    bloques = [{'texto':'**Conclusión**', 'fuentes':[]},
               {'texto':'Fundamento.', 'fuentes':['F1','F2']}]
    texto = crag._citar_swu(json.dumps(bloques), {'F1':fuente,'F2':fuente})
    assert texto == '**Conclusión**\n\nFundamento. (Reglamento, pág. 12-13)'


@pytest.mark.parametrize('dato', [
    'texto libre', '{}', '[]', '[null]', '[{"texto":"Sí", "fuentes":["F9"]}]',
    '[{"texto":"Según la sección 25.2", "fuentes":[]}]',
    '[{"texto":"Pág. 99", "fuentes":["F1"]}]',
])
def test_no_publicar_referencias_inventadas(dato):
    assert crag._citar_swu(dato, {'F1':{'documento':'R','paginas':'1'}}) == ''


def test_aclaracion_pago_solo_en_swu(monkeypatch):
    sistema = crag.ReglasCRAG(cliente=object(), db=object())
    consultas = []
    monkeypatch.setattr(sistema, '_embeddings', lambda textos: consultas.extend(textos) or [[0]])
    monkeypatch.setattr(sistema, '_buscar', lambda *args, **kw: [])
    pregunta = '¿Tengo suficientes recursos para jugar mi unidad?'
    sistema.consultar(pregunta, crag.SWU)
    sistema.consultar(pregunta, 'magic_the_gathering')
    assert 'líder y la base' in consultas[0]
    assert consultas[1] == pregunta
    for dato in ('coste', 'aspectos', 'modificadores'):
        assert dato in crag.INSTRUCCIONES_SWU


def test_presentacion_conserva_las_paginas_y_no_altera_otros_juegos():
    pytest.importorskip('streamlit')
    from galeria_swu import formato_respuesta_swu
    mensaje = 'Sí.\n\nMotivo. (SWH_Comp_Rules_v9_0, pág. 7 · SWH_Comp_Rules_v9_0, pág. 9)'
    assert formato_respuesta_swu(mensaje) == '**Sí.**\n\nMotivo. (SWH_Comp_Rules_v9_0, págs. 7, 9)'
    assert formato_respuesta_swu('Otra respuesta.') == 'Otra respuesta.'
