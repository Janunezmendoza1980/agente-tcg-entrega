"""
Herramienta propia: consulta de la banlist (listas de cartas prohibidas).

Requisitos del enunciado y cómo se cumplen:
  - Solo lectura: únicamente abre el JSON en modo lectura; no escribe nada.
  - Argumentos validados: pydantic rechaza juegos desconocidos, cartas vacías
    o demasiado largas y campos extra. El modelo puede equivocarse al rellenar
    los argumentos; el código no se fía de él.
  - Alcance pequeño: una selección parcial de datos oficiales (datos/banlist.json).

Dos usos: con `carta` consulta una carta; sin `carta` lista todas las cartas
registradas del juego. Los juegos válidos salen del propio JSON: para añadir
uno basta con añadir su bloque en datos/banlist.json, sin tocar este código.
"""

import json
import re
import unicodedata

from pydantic import BaseModel, ConfigDict, Field, field_validator

import config


def _leer_datos():
    with open(config.DATOS_BANLIST, "r", encoding="utf-8") as f:
        return json.load(f)


def juegos_disponibles():
    """Juegos con datos en el JSON (las claves que empiezan por _ son avisos)."""
    return sorted(k for k, v in _leer_datos().items() if not k.startswith("_") and isinstance(v, dict))


class ArgsBanlist(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    juego: str
    carta: str | None = Field(default=None, min_length=2, max_length=80)
    formato: str | None = Field(default=None, min_length=2, max_length=80)

    @field_validator("juego")
    @classmethod
    def _juego_conocido(cls, valor):
        disponibles = juegos_disponibles()
        if valor not in disponibles:
            raise ValueError(f"juego desconocido; disponibles: {', '.join(disponibles)}")
        return valor


def _normalizar(texto):
    """'Dragón de Cristal' y 'dragon de cristal' son la misma carta."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", " ", texto.casefold()).strip()


def consultar_banlist(args):
    """
    `args` es un dict (lo que devuelve el modelo). Lanza pydantic.ValidationError
    si no es válido; el grafo lo convierte en una petición de aclaración.
    """
    datos_validos = ArgsBanlist.model_validate(args)
    cartas = _leer_datos().get(datos_validos.juego, {})

    # Sin carta: lista completa del juego.
    if datos_validos.carta is None:
        lista = [
            {"carta": ficha.get("nombre") or clave.title(), **{k: v for k, v in ficha.items() if k != "nombre"}}
            for clave, ficha in sorted(cartas.items())
        ]
        return {"juego": datos_validos.juego, "lista": lista, "formato_solicitado": datos_validos.formato}

    ficha = cartas.get(_normalizar(datos_validos.carta))
    if ficha is None:
        return {
            "juego": datos_validos.juego,
            "carta": datos_validos.carta,
            "encontrada": False,
            "estado": "desconocida",
        }
    return {
        "juego": datos_validos.juego,
        "carta": datos_validos.carta,
        "encontrada": True,
        "formato_solicitado": datos_validos.formato,
        **ficha,
    }


def formatear_banlist(resultado):
    """Los formatos enumerados no implican legalidad en los demás."""
    from idioma_jc import idioma
    if idioma.get() == 'en':
        from legalidad_swu import english
        return english(resultado)
    if resultado.get("dictamen_swu"):
        return resultado["dictamen_swu"]
    aviso = "Selección parcial; consulta la fuente oficial para confirmar su vigencia."
    if resultado.get('ambigua'):
        return f"La carta «{resultado['carta']}» es ambigua; indica su código: " + ', '.join(resultado['candidatas']) + '. ' + aviso
    if "lista" in resultado:
        if not resultado["lista"]:
            return f"No hay cartas registradas para {resultado['juego']}. {aviso}"
        return "\n".join([f"Cartas registradas de {resultado['juego']}:" ] +
            [formatear_banlist({"juego":resultado["juego"], "encontrada":True, "formato_solicitado":resultado.get("formato_solicitado"), **c}) for c in resultado["lista"]])
    if not resultado["encontrada"]:
        return f"No tengo registrada la carta «{resultado['carta']}» en {resultado['juego']}; su legalidad es desconocida. {aviso}"
    restricciones = resultado.get("restricciones", [])
    formato = resultado.get("formato_solicitado")
    if formato:
        restricciones = [x for x in restricciones if _normalizar(x['formato']) == _normalizar(formato)]
    if not restricciones:
        return f"No hay una prohibición registrada para «{resultado['carta']}» en el formato solicitado; su legalidad es desconocida. {aviso}"
    lineas = [f"«{resultado['carta']}» en {resultado['juego']}:"]
    for r in restricciones:
        texto = f"- {r['formato']}: {r['estado'].upper()}"
        if r.get('desde'):
            texto += f" desde {r['desde']}"
        texto += f". Fuente: {r['fuente']} (consulta: {r['consultado']})."
        lineas.append(texto)
    return "\n".join(lineas + [aviso])
