"""Servidor MCP de banlist e inventario SWU, por stdio o HTTP privado."""
import os
from typing import Literal

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

import banlist_db
import cartas_swu_db

mcp = FastMCP("Asistente TCG", host=os.getenv("MCP_HOST", "127.0.0.1"),
              port=int(os.getenv("MCP_PORT", "8001")), stateless_http=True, json_response=True)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def consultar_banlist(juego: str, carta: str | None = None, formato: str | None = None) -> dict:
    """Consulta restricciones parciales; una carta no registrada tiene legalidad desconocida."""
    if juego.lower().replace(':','').replace(' ', '_') in ('swu','star_wars_unlimited'):
        import legalidad_swu
        return legalidad_swu.consultar(carta, formato)
    return banlist_db.consultar(juego, carta, formato)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def listar_juegos_banlist() -> dict:
    """Lista los identificadores de juegos registrados en la banlist."""
    return {"juegos": banlist_db.juegos()}


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def buscar_cartas_swu(consulta: str, idioma: Literal['es', 'en'] = 'es',
                      tipo: str | None = None, limite: int = 8, coleccion: str | None = None) -> dict:
    """Busca cartas de SWU por título, subtítulo, código estándar o UUID. Usa inglés si falta español.

    Colección por siglas o nombre completo. Tipo opcional en español o inglés. Devuelve hasta 12 candidatas con URL de imágenes y el total.
    Admite título (código). Ante estado incompatible pide confirmar los datos.
    Pide aclaración ante ambigüedad. La ausencia no indica ilegalidad.
    """
    return cartas_swu_db.buscar(consulta, idioma, tipo, limite, coleccion)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def consultar_cartas_swu(referencias: str | list[str], idioma: Literal['es', 'en'] = 'es',
                         detalle: Literal['ficha', 'notas', 'completo'] = 'completo') -> dict:
    """Recupera de 1 a 12 cartas de SWU por código, UUID o título con subtítulo opcional.

    Admite «líder Vader de HMW» y «Vader from Homeworlds». Resultados en orden de entrada y fichas únicas por carta_id con URL de imágenes
    por cara e idioma, destinadas solo a la interfaz. Solo resuelve
    coincidencias exactas inequívocas. Admite título (código) y devuelve
    incompatible si se contradicen. 'ficha' incluye texto y erratas, 'notas'
    incluye aclaraciones y erratas, 'completo' devuelve ambos. Pilotaje puede
    aparecer en accion_epica. Una reimpresión remite a la ficha compartida.
    """
    return cartas_swu_db.consultar(referencias, idioma, detalle)


if __name__ == '__main__':
    mcp.run(transport=os.getenv('MCP_TRANSPORT', 'stdio'))
