from scripts.preparar_corpus import fragmentar
import pytest


def test_fragmentacion_cubre_el_texto_y_conserva_solape():
    partes = list(fragmentar('ABCDEFGHIJKL', tamano=5, solape=2))
    assert partes == ['ABCDE', 'DEFGH', 'GHIJK', 'JKL']


def test_rechaza_solape_que_no_avanza():
    with pytest.raises(ValueError):
        list(fragmentar('texto', tamano=5, solape=5))
