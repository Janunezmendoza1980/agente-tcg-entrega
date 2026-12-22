"""El catálogo comparte rutas públicas. Los adjuntos privados siguen otro circuito."""
import re

_CDN = re.compile(r'https://cdn\.starwarsunlimited\.com//?[A-Za-z0-9_-]+\.png')
_ASMODEE = re.compile(r'https://cdn\.svc\.asmodee\.net/production-payload-swu/card_medias/'
                      r"(?:[a-zA-Z0-9_'-]|%20)+\.png")


def url_cdn(valor):
    # La ruta de muchos originales empieza por dos barras. No normalizarla.
    if isinstance(valor, str) and len(valor) <= 512 and (_CDN.fullmatch(valor) or _ASMODEE.fullmatch(valor)):
        return valor
    return None


def imagenes(textos):
    """Devuelve solo caras e idiomas con URL permitida. La interfaz prefiere ES."""
    salida = {}
    for cara in ('anverso', 'reverso'):
        for idioma in ('es', 'en'):
            fila = textos.get(idioma) or {}
            url = url_cdn(fila.get(f'imagen_{cara}_url'))
            if url:
                salida.setdefault(cara, {})[idioma] = url
    return salida
