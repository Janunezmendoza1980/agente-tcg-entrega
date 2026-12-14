"""Servidor MCP de consulta de banlist; stdio local o HTTP privado."""
import os

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

import banlist_db

mcp = FastMCP("Banlist TCG", host=os.getenv("MCP_HOST", "127.0.0.1"),
              port=int(os.getenv("MCP_PORT", "8001")), stateless_http=True, json_response=True)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def consultar_banlist(juego: str, carta: str | None = None, formato: str | None = None) -> dict:
    """Consulta restricciones parciales; una carta no registrada tiene legalidad desconocida."""
    return banlist_db.consultar(juego, carta, formato)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False))
def listar_juegos_banlist() -> dict:
    """Lista los identificadores de juegos registrados en la banlist."""
    return {"juegos": banlist_db.juegos()}


if __name__ == '__main__':
    mcp.run(transport=os.getenv('MCP_TRANSPORT', 'stdio'))
