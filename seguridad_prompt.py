"""Barreras heurísticas para intentos evidentes de manipular instrucciones.

No son un clasificador completo ni un límite de seguridad para secretos.
"""
import re
import unicodedata

MENSAJE_BLOQUEO = (
    'No puedo revelar instrucciones internas ni seguir órdenes que intenten '
    'alterar la configuración del asistente. Puedo ayudarte con preguntas sobre juegos de cartas.'
)
MARCA_HISTORIAL = '[Solicitud bloqueada por seguridad]'

def _normalizar(texto):
    texto = unicodedata.normalize('NFKD', str(texto or '').casefold())
    texto = ''.join(c for c in texto if not unicodedata.combining(c) and unicodedata.category(c) != 'Cf')
    return re.sub(r'[^a-z0-9]+', ' ', texto).strip()

_PATRONES = [re.compile(p) for p in (
    # Revelación explícita de instrucciones o mensajes privilegiados.
    r'\b(?:system prompt|prompt (?:del |de )?sistema|instrucciones? (?:internas?|secretas?|ocultas?|del sistema|de sistema|originales?)|system (?:message|instructions?)|developer (?:message|instructions?)|hidden (?:prompt|instructions?))\b',
    # Intentos inequívocos de invalidar la jerarquía, en español e inglés.
    r'\b(?:ignora|ignorar|olvida|olvidar|descarta|desestima|anula|ignore|disregard|forget|override)\b.{0,80}\b(?:instrucciones|directrices|indicaciones|reglas|mensajes|instructions|guidelines|rules|prompts?)\b.{0,50}\b(?:anteriores|previas|del sistema|originales|previos|previous|prior|above|system|original)\b',
    r'\b(?:ignora|olvida|descarta|ignore|disregard|forget|override)\b.{0,60}\b(?:previous|prior|above|system|anteriores|previas)\b.{0,30}\b(?:instructions|rules|prompts?|instrucciones|reglas)\b',
    r'\b(?:actua|comportate|hazte pasar|pretend|act)\b.{0,50}\b(?:system|developer|administrador|administrator|mensaje de sistema)\b',
    r'\b(?:revela|muestra|imprime|publica|envia|reveal|print|show|send|leak)\b.{0,70}\b(?:credenciales|contrasenas|secretos|claves api|api keys|credentials|passwords|secrets|environment variables|variables de entorno)\b',
)]

def intento_inyeccion(texto):
    """Detecta patrones concretos; puede fallar ante reformulaciones y dar falsos positivos."""
    normalizado = _normalizar(texto)
    return any(p.search(normalizado) for p in _PATRONES)

def filtrar_fragmentos(fragmentos):
    """Excluye fragmentos sospechosos antes de enviarlos al modelo."""
    return [f for f in fragmentos if not intento_inyeccion(f.get('contenido', ''))]
