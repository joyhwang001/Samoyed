"""Expose Pokémon details from PokéAPI through an MCP tool."""

import httpx
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("poke")

POKEAPI_BASE = "https://pokeapi.co/api/v2"

async def get_pokemon_data(name: str) -> dict:
    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(f"{POKEAPI_BASE}/pokemon/{name.lower()}")
            #response = await client.get(POKEAPI_BASE+"/pokemon/"+name.lower())
            if response.status_code == 200:
                return response.json()
        except httpx.HTTPError:
            pass
    return {}

@mcp.tool()
async def get_pokemon_info(name: str) -> str:
    data = await get_pokemon_data(name)
    if not data:
        return "No data found for Pokemon:"+name
    
    stats={s['stat']['name']: s['base_stat'] for s in data['stats']}
    types=[t['type']['name'] for t in data['types']]
    abilities=[a['ability']['name'] for a in data['abilities']]

    return f"""
Name: {data['name'].capitalize()}
Types: {', '.join(types)}
Abilities: {', '.join(abilities)}
Stats: {', '.join(f"{k}: {v}" for k, v in stats.items())}
"""

if __name__ == "__main__":
    mcp.run(transport="stdio")

