import pytest
import marca_judgecall as jc


@pytest.mark.parametrize('paso,gesto', [
    ('Identificando la consulta', 'duda'),
    ('Consultando el inventario de cartas', 'lupa'),
    ('Consultando las normas de juego organizado', 'lectura'),
    ('Consultando el reglamento', 'lectura'),
    ('Verificando la respuesta', 'lupa'),
])
def test_gesto(paso, gesto):
    assert jc.gesto_paso(paso) == gesto


def test_respuesta_y_duda_solo_se_animan_al_recibirlas():
    for texto, gesto in [('No he podido verificar la respuesta', 'duda'),
                         ('Puedes atacar.', 'silbato')]:
        assert jc.avatar(texto, True) == jc.GESTOS[gesto]
        assert jc.avatar(texto, False) == jc.GESTOS[gesto + '-fijo']


def test_animaciones_accesibles():
    for gesto in ('parpadeo','saludo','lectura','lupa','silbato','celebracion','duda'):
        assert jc.GESTOS[gesto].startswith('data:image/svg+xml;base64,')
        assert 'prefers-reduced-motion' in (jc.ASSETS / 'jc' / (gesto+'.svg')).read_text('utf8')
