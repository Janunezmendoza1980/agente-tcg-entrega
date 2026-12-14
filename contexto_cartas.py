"""Recupera descripciones de imágenes de la conversación, no respuestas del modelo."""
import re
from seguridad_prompt import intento_inyeccion

MARCADOR = '[DESCRIPCIÓN DE LAS IMÁGENES ADJUNTAS]'
MAX_MENSAJES = 20
MAX_CARTAS = 12
MAX_TEXTO = 8000

def cartas_anteriores(mensajes):
    cartas = []
    for turno, mensaje in enumerate((mensajes or [])[-MAX_MENSAJES:], start=1):
        if mensaje.get('role') != 'user':
            continue
        textos = mensaje.get('imagenes_descritas')
        origen = 'imagen_usuario'
        if textos is None:
            contenido = mensaje.get('content') or ''
            if MARCADOR not in contenido:
                continue
            bloque = contenido.split(MARCADOR, 1)[1]
            textos = [x.strip() for x in re.split(r'(?m)(?=^IMAGEN \d+:\s*$)', bloque) if x.strip()]
            origen = 'imagen_historial_antiguo'
        if not isinstance(textos, list):
            continue
        for numero, texto in enumerate(textos, start=1):
            if isinstance(texto, str) and texto.strip() and len(texto) <= MAX_TEXTO and not intento_inyeccion(texto):
                cartas.append({'id': f'h{turno}i{numero}', 'origen': origen, 'contenido': texto})
    return cartas[-MAX_CARTAS:]

def cartas_actuales(textos):
    return [{'id': f'actual-{i}', 'origen': 'imagen_usuario', 'contenido': texto}
            for i, texto in enumerate(textos or [], 1) if isinstance(texto, str) and texto.strip()]
