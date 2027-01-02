"""Contratos con dobles locales. No evalúan la precisión del modelo."""
from contextlib import nullcontext
import pytest
import dictamen_swu as d

P = '¿Con Formidable el daño llega a la base si la defensora desaparece?'
REGLA = 'The attacker deals its combat damage to the defending base.'
F = [dict(contenido=REGLA, fuente=dict(documento='Manual', paginas='31', referencia='7.5.7.f'))]
SI = '**Sí, llega a la base.**'
NO = '**No, se pierde.**'


def revision(estado='ok', fallos=(), inversion=False):
    return dict(estado=estado, detalle='detalle privado', fallos=list(fallos), inversion=inversion)


def cambio(valor='no', texto='No, se pierde.'):
    return dict(estado='resolver', veredicto=valor, conclusion=texto, calculos=[],
                fundamentos=[dict(texto='Efecto del ataque.', fuentes=['F1'])])


def ejecutar(monkeypatch, respuestas, original=SI, valor='si', pregunta=P):
    llamadas, meta = [], {}
    cola = iter(respuestas)
    def pedir(cliente, tipo, prompt, datos, esquema, limite):
        llamadas.append(tipo)
        if 'Formidable' in pregunta:
            assert datos['terminos']['Formidable']=='overwhelm'
        assert datos['reglamento']['F1']['fuente']['referencia']=='7.5.7.f'
        return next(cola)
    monkeypatch.setattr(d, 'pedir', pedir)
    monkeypatch.setattr(d, 'observacion', lambda *_: nullcontext())
    monkeypatch.setattr(d, 'actualizar', lambda span, metadata: meta.update(metadata))
    salida = d.validar(None,pregunta,original,F,[],dict(veredicto=valor))
    assert next(cola,None) is None
    assert 'privado' not in str(meta) and pregunta not in str(meta)
    return salida, llamadas, meta


def test_sin_llamada_nueva(monkeypatch):
    salida, llamadas, meta = ejecutar(monkeypatch,[revision()])
    assert salida==(SI,'respaldada') and llamadas==['Validación SWU']
    assert meta['inicial']==meta['final']=='si'


@pytest.mark.parametrize('fuente,cita',[('F99',REGLA),('F1','Texto ajeno a la regla'),('F1','the')])
def test_no_invertir_con_prueba_falsa(monkeypatch,fuente,cita):
    salida, llamadas, meta = ejecutar(monkeypatch,[
        revision('contradiccion',['excepcion']), cambio(), revision(),
        dict(eleccion='correccion',fuente=fuente,extracto=cita)])
    assert salida==('','no_respaldada') and meta['inversion']
    assert llamadas.count('Contraste SWU')==1 and meta['final']=='incierto'


def test_rechazo_injustificado_formidable(monkeypatch):
    salida, llamadas, meta = ejecutar(monkeypatch,[
        revision('identidad',['habilidad']), cambio('no','No, solo Abrumar lo permite.'),
        dict(eleccion='inicial',fuente='F1',extracto=REGLA)])
    assert salida==(SI,'respaldada') and meta['contraste']=='inicial'
    assert llamadas.count('Validación SWU')==1


def test_inversion_justificada(monkeypatch):
    salida, llamadas, meta = ejecutar(monkeypatch,[
        revision('contradiccion',['excepcion']), cambio('si','Sí, llega a la base.'),
        revision(inversion=True), dict(eleccion='correccion',fuente='F1',extracto=REGLA)],NO,'no')
    assert salida[0].startswith(SI) and salida[1]=='corregida'
    assert meta['inicial']=='no' and meta['final']=='si' and len(llamadas)==4


def test_mismo_veredicto_distinto_objetivo(monkeypatch):
    salida, _, meta = ejecutar(monkeypatch,[
        revision('incompleta',['alcance']), cambio('si','Sí, llega a otra unidad.'),
        revision(inversion=True),dict(eleccion='duda',fuente='SIN_EVIDENCIA',extracto='')])
    assert not salida[0] and meta['inversion']


def test_correccion_estilo_sin_contraste(monkeypatch):
    salida, llamadas, _ = ejecutar(monkeypatch,[
        revision('incompleta',['alcance']),cambio('si','Sí, llega a la base.'),revision()])
    assert salida[1]=='corregida' and 'Contraste SWU' not in llamadas


def test_no_restaurar_error_local(monkeypatch):
    salida, _, _ = ejecutar(monkeypatch,[cambio(),revision(),
        dict(eleccion='inicial',fuente='F1',extracto=REGLA)],NO,'si')
    assert not salida[0]


def test_controles_de_operandos():
    op = dict(operacion='vida',numeros=[5,0,-1,-2],exigidos=[],aportados=[],resultado=6)
    assert d.comprobar_operaciones([op])
    assert not d.comprobar_operaciones([dict(op,numeros=[5,0,-1,2],resultado=2)])


def test_duda_sin_fallo():
    assert d.datos('¿Qué hace Emboscada?',F,[])['terminos'] == {'Emboscada':'ambush'}


def test_cambio_cantidad_sin_operacion(monkeypatch):
    salida, _, meta = ejecutar(monkeypatch,[
        revision('incompleta',['alcance']), cambio('cantidad','Recibe 2 daños.'),
        revision(),dict(eleccion='duda',fuente='SIN_EVIDENCIA',extracto='')],
        '**Recibe 3 daños.**','cantidad','¿Cuánto daño recibe?')
    assert not salida[0] and meta['inversion']


def test_terminos_ingles(monkeypatch):
    salida, _, meta = ejecutar(monkeypatch,[
        revision('identidad',['habilidad']), cambio('no','Overwhelm is not Formidable.'),
        dict(eleccion='inicial',fuente='F1',extracto=REGLA)],
        '**Yes, damage reaches the base.**','si','Does Overwhelm apply?')
    assert salida[1]=='respaldada' and meta['revision_final']=='identidad'


def test_contraste_vertex_sin_enum_vacio(monkeypatch):
    def pedir(cliente, tipo, prompt, datos, esquema, limite):
        assert tipo == 'Contraste SWU'
        campos = esquema['properties']
        assert campos['fuente']['enum'] == ['SIN_EVIDENCIA', 'F1']
        assert all(v.strip() for campo in campos.values() for v in campo.get('enum', []))
        assert 'SIN_EVIDENCIA' in prompt
        return dict(eleccion='correccion', fuente='SIN_EVIDENCIA', extracto=REGLA)
    monkeypatch.setattr(d, 'pedir', pedir)
    assert d.contrastar(None, P, F, [], {}, {}, 'contradicción') == 'duda'
