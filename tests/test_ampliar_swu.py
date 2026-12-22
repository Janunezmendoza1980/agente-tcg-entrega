from collections import Counter

import pytest

from codigos_swu import REIMPRESIONES, codigo
from scripts.ampliar_swu import ESTANDAR, INVENTARIO, TABLAS, agrupar, pendientes
from scripts.importar_swu import crear_texto


def test_reimpresiones_sin_ciclos_y_conciliadas():
    assert sum(ESTANDAR.values()) == sum(INVENTARIO.values()) + len(REIMPRESIONES)
    assert not REIMPRESIONES.keys() & set(REIMPRESIONES.values())
    assert Counter(ref.split('-')[0] for ref in REIMPRESIONES) == Counter(ESTANDAR) - Counter(INVENTARIO)
    assert all(codigo(ref) == destino == codigo(destino) for ref, destino in REIMPRESIONES.items())


@pytest.mark.parametrize('ref,esperado', [('ts26 1/88','TS26-001'), ('IC27_001','IC27-001'),
                                          ('IC27-194','SOR-246'), ('HMW T02','HMW-T002'),
                                          ('LOF-T03','LOF-T003'), ('C-3PO',''), ('ABC-033','')])
def test_codigos(ref, esperado):
    assert codigo(ref) == esperado


def test_agrupa_repeticiones_incluso_en_un_set_y_excluye_variantes():
    base = dict(setCode='IBH', id='IBH_003', name='Prueba', subtitle=None, type='Unit',
                variantType='Standard', arena=None, cost=1, power=1, hp=2, type2=None,
                traits=[], aspects=[], keywords=[], isUnique=False, doubleSided=False)
    otra = dict(base, id='IBH_004')
    grupos = agrupar([otra, dict(base, variantType='Foil'), base])
    assert list(grupos.values()) == [[base, otra]]
    with pytest.raises(ValueError, match='Revisar'):
        agrupar([base, dict(otra, cost=2)])


def test_seleccion_de_altas_y_repeticion():
    previo = {'a':('SOR-001','1'), 'b':('IBH-003','2')}
    final = dict(previo, c=('HMW-001','3'))
    filas = {k:[dict(carta_id='2', clave_juego='b'),dict(carta_id='3', clave_juego='c')] for k in TABLAS}
    assert all(v == [filas[t][1]] for t,v in pendientes(filas,final,previo).items())
    assert not any(pendientes(filas,final,final).values())
    with pytest.raises(ValueError, match='piloto'):
        pendientes(filas,final,{})
    with pytest.raises(ValueError, match='identidades'):
        pendientes(filas,final,dict(previo,b=('IBH-003','otro')))


def test_errata_parcial_conserva_efecto_anterior():
    c = dict(id='ASH_179', name='Test', subtitle=None, frontText='When Played: First.\nOn Attack: Old.',
             backText=None, deployBox=None, epicAction=None, doubleSided=False,
             additionalRulings=['(ERRATA) On Attack: New.'])
    t = crear_texto(c, {}, 'uid', 'en')
    assert t['correcciones']['anverso'] == 'When Played: First.\nOn Attack: New.'
    assert t['anverso'].endswith('Old.')
