import pytest
from codigos_swu import COLECCIONES
from colecciones_swu import SETS, coleccion, recuperar_filtro
from cartas_swu_db import _referencia


@pytest.mark.parametrize('codigo', COLECCIONES)
def test_alias_oficiales(codigo):
    for alias in (codigo, *SETS[codigo]):
        assert coleccion(alias.lower()) == codigo
        assert _referencia('Darth Vader (' + alias + ')', 0)['serie'] == codigo


@pytest.mark.parametrize('nombre', ['el Vader de HMW','Vader from Homeworlds','Vader de Mundos de origen','HMW Vader'])
def test_filtro(nombre):
    ref = _referencia(nombre, 0)
    assert (ref['clave'], ref['serie']) == ('darthvader', 'HMW')


def test_filtro_router():
    ref = recuperar_filtro('Darth Vader', '¿Qué hace el líder Vader de HMW?')
    assert _referencia(ref, 0)['clase'] == 'Leader'
    assert recuperar_filtro('Luke', 'Luke y Vader de HMW') == 'Luke'
    assert _referencia('Vader HMW-007', 0)['codigo'] == 'HMW-007'
    assert _referencia('C-3PO', 0)['clave'] == 'c3po'
