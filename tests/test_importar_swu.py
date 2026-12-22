from collections import Counter
import uuid

import pytest

from scripts import importar_swu as swu


def carta(codigo='SOR_001', **extra):
    item = dict.fromkeys(('type2', 'arena', 'power', 'hp', 'frontText', 'backText',
                          'deployBox', 'epicAction', 'rules', 'subtitle'))
    item.update(id=codigo, setCode=codigo.split('_')[0], name='Prueba', type='Unit',
                variantType='Standard', externalUid=codigo, cost=2, traits=[], keywords=[],
                isUnique=False, doubleSided=False, aspects=['Command', 'Command'],
                additionalRulings=[])
    item.update(extra)
    return item


def test_identidad_sin_acabado_ni_codigo():
    base = swu.identidad(carta())
    assert base == swu.identidad(carta('SHD_002', name='  PRUEBA ', variantType='Foil'))
    assert base != swu.identidad(carta(type='Leader'))
    assert base != swu.identidad(carta(subtitle='Otra unidad'))
    assert swu.clave('  LegIÓN ') == 'legion'


def test_reimpresion_no_borra_diferencias_de_juego():
    with pytest.raises(ValueError, match='cost'):
        swu.comparar(carta('SOR_215'), carta('SHD_223', cost=3))
    with pytest.raises(ValueError, match='aspects'):
        swu.comparar(carta(), carta(aspects=['Command']))


def test_importacion_minima_preserva_identidad_al_reordenar(monkeypatch):
    monkeypatch.setattr(swu, 'PILOTO', {'SOR': 1, 'SHD': 1})
    monkeypatch.setattr(swu, 'IDENTIDADES', 1)
    base = carta('SOR_001', additionalRulings=['Nota.'])
    copia = carta('SHD_020', additionalRulings=['Nota.', 'Otra.'])
    foil = carta('SOR_123', variantType='Foil')
    z = {c['id']: dict(name={'en': 'Prueba', 'es': 'Prueba'}, subtitle=None, cost=2, power=None, hp=None,
                       type='Unit', upgrade_hp=None, upgrade_power=None) for c in (base, copia)}
    db = {k: dict(Name='Prueba', Cost='2', Type='Unit', Aspects=base['aspects']) for k in z}
    def simular(datos):
        return swu.preparar(dict(cards=datos, meta={'exportedAt': '2026-12-21'}), z, db)[0]
    f = simular([base, copia, foil])
    assert f == simular([foil, copia, base])
    assert [r['codigo_ref'] for r in f['swu_carta']] == ['SOR-001']
    assert Counter(t['idioma'] for t in f['swu_texto']) == {'en': 1, 'es': 1}
    assert [a['cantidad'] for a in f['swu_aspecto']] == [2]
    assert len(f['swu_nota']) == 2


def test_fuente_incompleta():
    with pytest.raises(ValueError, match='incompletas'):
        swu.preparar({'cards': []}, {}, {})


def test_pilotaje_preservado_al_corregir():
    c = carta('JTL_086', epicAction='Piloting [X]\nWhen played as an upgrade: Original',
              additionalRulings=['(ERRATA) When played as an upgrade: Corrected'])
    t = swu.crear_texto(c, {}, 'id', 'en')
    assert not t['anverso']
    assert 'Original' in t['accion_epica']
    assert t['correcciones']['accion_epica'] == 'Piloting [X]\nWhen played as an upgrade: Corrected'


def test_contrabando_preservado():
    c = carta('SHD_204', frontText='Anterior\nSmuggle [X]', additionalRulings=['(ERRATA) Nuevo'])
    t = swu.crear_texto(c, {}, 'id', 'en')
    assert t['correcciones']['anverso'] == 'Nuevo\nSmuggle [X]'


def test_errata_desconocida_bloquea_carga():
    with pytest.raises(ValueError, match='enmienda'):
        swu.crear_texto(carta(additionalRulings=['(ERRATA) Cambia']), {}, 'id', 'en')


def test_aclaracion_superada_necesita_sustituta():
    c = carta('SOR_138', additionalRulings=[swu.SUPERADAS['SOR_138']])
    with pytest.raises(ValueError, match='sustitutiva'):
        swu.notas([c], {'SOR_138': {}}, str(uuid.uuid4()))


def test_no_asociar_traducciones_desalineadas():
    tabla = '<tr><td>12/1/2025</td><td>Uno</td></tr>'
    t = {'rules_styled': {'en': tabla, 'es': tabla + tabla}}
    assert swu.traducciones(t)['uno'] == ('2025-12-01', None)
