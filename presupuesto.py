"""Importes en millonésimas de USD. Una reserva por intento físico del SDK."""
from math import ceil
import consumo
import control_tcg as control

# Vertex estándar. Redondeo al alza sobre global y regional, sin descuentos.
PRECIOS = {'gemini-3.5-flash': (1.65, 9.90),
           'gemini-embedding-001': (0.20, 0),
           'gemini-3.8-flash-lite-tts': (1, 12)}


def longitud(valor):
    if isinstance(valor,(list,tuple)):
        return sum(longitud(v) for v in valor)
    if getattr(valor,'inline_data',None):
        if valor.inline_data.mime_type.startswith('audio/'):
            if not control.voz_permitida():
                raise control.Limite("Audio reservado al administrador.")
            return 65536
        return 16384
    return len(str(valor).encode('utf-8'))


def estimacion(model,contents,config):
    if model not in PRECIOS:
        raise control.Limite("Modelo sin tarifa autorizada.")
    entrada,salida = PRECIOS[model]
    if model == 'gemini-embedding-001':
        return ceil(entrada*2048*len(contents))
    if model.endswith('tts') and not control.voz_permitida():
        raise control.Limite("Audio reservado al administrador.")
    # Los prompts se acotan en bytes UTF-8. Margen para esquema e instrucciones.
    n = longitud(contents)+longitud(config)+4096
    m = config.max_output_tokens or 65536
    return ceil(entrada*n+salida*m)


def protegido(funcion, *, model, contents, config):
    if not control.web():
        return funcion(model=model,contents=contents,config=config)
    maximo = estimacion(model,contents,config)
    cargo = control.reservar(model,maximo)
    respuesta = funcion(model=model,contents=contents,config=config)
    uso = consumo.uso_de_respuesta(respuesta)
    if uso['entrada'] is not None and uso['salida'] is not None:
        e,s = uso['entrada'],uso['salida']+(uso['razonamiento'] or 0)
        a,b = PRECIOS[model]
        control.liquidar(cargo,ceil(a*e+b*s),e+s)
    # Si Vertex no ofrece uso o hay timeout, la reserva sigue contabilizada.
    return respuesta
