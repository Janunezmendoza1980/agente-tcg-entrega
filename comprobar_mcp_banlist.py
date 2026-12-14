"""Comprobación de lectura MCP contra la selección cargada en Neon."""
import asyncio
import json
from mcp.shared.memory import create_connected_server_and_client_session
from mcp_banlist import mcp

async def main():
    casos = [
        ('magic_the_gathering', 'Ancient Den', 'prohibida'),
        ('digimon_card_game', 'EX1-066', 'restringida a 1 copia'),
        ('one_piece_card_game', 'OP03-040', 'prohibida'),
    ]
    async with create_connected_server_and_client_session(mcp) as session:
        for juego, carta, esperado in casos:
            result = await session.call_tool('consultar_banlist', {'juego': juego, 'carta': carta})
            datos = result.structuredContent or json.loads(result.content[0].text)
            assert not result.isError and datos['encontrada']
            assert any(r['estado'] == esperado for r in datos['restricciones'])
            print(f"{juego}: {datos['carta']} — {esperado}")
        result = await session.call_tool('consultar_banlist', {'juego': 'one_piece_card_game', 'carta': 'Carta inexistente'})
        datos = result.structuredContent or json.loads(result.content[0].text)
        assert datos['estado'] == 'desconocida'
        print('Carta no registrada: legalidad desconocida')

if __name__ == '__main__':
    asyncio.run(main())
