import legalidad_swu as l
from herramienta import formatear_banlist


def test_formatos():
    assert l.evaluar('ASH-079','Premier') == 'suspendida'
    assert l.evaluar('ASH-079','Eternal').startswith('legal')
    assert l.evaluar('JTL-024','Eternal') == 'suspendida'
    assert 'rotación' in l.evaluar('SOR','Premier',True)
    assert 'HMW' in formatear_banlist(l.consultar('Homeworlds', 'Premier'))
    assert 'FFG' in formatear_banlist(l.consultar(None, None))
    assert 'Solo hay' in l.consultar(None, 'Draft')['dictamen_swu']


def test_ambigua(monkeypatch):
    monkeypatch.setattr(l.cartas_swu_db,'buscar',lambda *a,**k:dict(estado='ambigua',candidatas=[dict(codigo_ref='HMW-007')]))
    assert 'sin confirmar' in l.consultar('Vader','Premier')['dictamen_swu']


def test_reimpresion():
    assert l.evaluar('SOR-112','Premier') == l.evaluar('ASH-122','Premier')
    assert l.evaluar('SOR-112','Premier').startswith('legal')
    assert l.evaluar('G25','Premier',True) == 'sin confirmar'


def test_suspensiones_por_formato():
    assert set(l.SUSP['Premier']) == {'ASH-011','ASH-052','ASH-079','ASH-248','SEC-179'}
    assert set(l.SUSP['Eternal']) == {'JTL-024'}
    assert len(l.SETS['Eternal']) == 12 and len(l.SETS['Premier']) == 8
