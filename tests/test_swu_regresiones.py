"""Control de referencias de naves, citas y cálculos de SWU sin llamar a Vertex."""
import pytest

import dictamen_swu as d
from cartas_swu_db import _referencia
from codigos_swu import separar_referencia


@pytest.mark.parametrize('modelo', ['ARC-170','HWK-290','ST-149'])
def test_modelo_es_parte_del_titulo(modelo):
    titulo = 'Unidad ' + modelo
    for texto in (titulo + ' (JTL-114)', 'JTL-114 ' + titulo):
        assert separar_referencia(texto, admitir_nuevos=True) == ('JTL-114', titulo)
    assert _referencia(titulo, 0)['codigo'] is None
    assert _referencia(modelo, 0)['codigo'] is None


def test_referencias_nuevas_y_conflictos():
    assert _referencia('Adept ARC-170 (JTL-114)',0)['clave']=='adeptarc170'
    assert _referencia('ARC-170 habilidoso',0)['clave']=='arc170habilidoso'
    assert _referencia('XYZ-001',0)['codigo']=='XYZ-001'
    for ref in ('SOR-091 JTL-014','XYZ-122 JTL-014'):
        assert separar_referencia(ref,admitir_nuevos=True)==('',ref)


FICHA = [dict(origen='catalogo_swu',id='JTL-114',contenido={'nombre':'ARC-170 habilidoso'})]
FRAGMENTO = dict(fuente=dict(documento='Manual',paginas='7'),contenido='Regla aplicable.')


def generar(monkeypatch, ids, fragmentos=(), cartas=FICHA):
    def pedir(*args):
        return dict(estado='resolver',calculos=[],conclusion='Conclusión',
                    fundamentos=[dict(texto='Detalle.',fuentes=ids)])
    monkeypatch.setattr(d,'pedir',pedir)
    return d.generar(None,'pregunta',fragmentos,cartas)


def test_titulo_con_numeros_pasa_por_revision(monkeypatch):
    monkeypatch.setattr(d,'pedir',lambda *_:dict(estado='ok',fallos=[],inversion=False,detalle=''))
    assert not d.revisar(None,'P','ARC-170 habilidoso (JTL-114)',[],FICHA,{})
    assert d.revisar(None,'P','ARC-170 habilidoso (JTL-115)',[],FICHA,{})


@pytest.mark.parametrize('ids',[['FICHA'],['[]'],[]])
def test_fuentes_solo_ficha(monkeypatch,ids):
    respuesta,control=generar(monkeypatch,ids)
    assert respuesta=='**Conclusión**\n\nDetalle.' and 'fallo' not in control


def test_fuentes_mixtas_y_duplicadas(monkeypatch):
    respuesta,control=generar(monkeypatch,['F1','[]','FICHA','F1'],[FRAGMENTO])
    assert respuesta.endswith('Detalle. (Manual, pág. 7)') and 'fallo' not in control


@pytest.mark.parametrize('ids',[['[]'],['FICHA'],['F1','F99'],['F1',''],['F1','Manual#7'],'F1',[]])
def test_nunca_inventar_o_eludir_citas_de_regla(monkeypatch,ids):
    respuesta,control=generar(monkeypatch,ids,[FRAGMENTO],[])
    assert not respuesta and control['fallo']


def test_esquema_por_consulta_sin_mezclar_hilos():
    def ids(n,cartas):
        esquema=d.esquema_para(d.datos('P',[FRAGMENTO]*n,cartas))
        return esquema['properties']['fundamentos']['items']['properties']['fuentes']['items']['enum']
    assert ids(2,FICHA)==['F1','F2','FICHA']
    assert ids(1,[])==['F1']
    assert ids(0,FICHA)==['FICHA']
    assert 'enum' not in d.LISTA['items']


@pytest.mark.parametrize('faltan',[0,1,2,4,8])
def test_recargo_sin_inventar_aspectos(faltan):
    assert d.calcular('penalizacion',[faltan])==2*faltan
    assert not d.comprobar_operaciones([dict(operacion='penalizacion',numeros=[faltan],
        exigidos=[],aportados=[],resultado=2*faltan)])


def test_calculos_incompletos_y_valores_imposibles():
    with pytest.raises(ValueError):
        d.calcular('penalizacion',[-1])
    with pytest.raises(ValueError):
        d.calcular('penalizacion',[1],['Cunning'])
    assert '3 números' in d.comprobar_operaciones([dict(operacion='fuerza',numeros=[1,1])])
    assert 'resultado es 4' in d.comprobar_operaciones([dict(operacion='penalizacion',
        numeros=[2],exigidos=[],aportados=[],resultado=2)])


@pytest.mark.parametrize('texto',[
    '¿Qué aspecto falta?', 'Necesito que indiques los aspectos de la base.',
    'Para resolver el ataque, dime cuántos daños tiene la unidad.'])
def test_peticion_de_dato_se_valida_con_o_sin_interrogacion(monkeypatch,texto):
    def modelo(cliente,tipo,instrucciones,*args):
        if tipo=='Validación SWU':
            assert 'dato concreto' in instrucciones
            estados=args[1]['properties']['estado']['enum']
            assert 'ok' in estados and 'aclaracion' not in estados
            return dict(estado='ok',fallos=[],inversion=False,detalle='')
        return dict(estado='aclarar',conclusion=texto,calculos=[],fundamentos=[])
    monkeypatch.setattr(d,'pedir',modelo)
    salida,control=d.generar(None,'P',[FRAGMENTO],[])
    assert salida=='**'+texto+'**' and control.get('aclaracion')
    assert d.validar(None,'P',salida,[FRAGMENTO],[],control)==(salida,'respaldada')


def test_no_publicar_respuesta_encubierta_como_aclaracion(monkeypatch):
    monkeypatch.setattr(d,'pedir',lambda *_:dict(estado='aclarar',conclusion='Cuesta cuatro.',calculos=[]))
    salida,control=d.generar(None,'P',[FRAGMENTO],[])
    assert not salida and control['fallo']
    monkeypatch.setattr(d,'pedir',lambda *_:dict(estado='sin_respaldo',detalle='Faltan datos'))
    assert d.revisar(None,'P','Dime si cuesta cuatro.',[FRAGMENTO],[],{'aclaracion':True})
