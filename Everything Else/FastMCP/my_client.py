"""Call the local to-do MCP server to create a sample task."""

import asyncio
from fastmcp import Client

client = Client("http://127.0.0.1:8000/to-do/mcp")
'''
async def call_tool(name: str):
    async with client:
        result = await client.call_tool("greet", {"name": name})
        print(result)

asyncio.run(call_tool("Ford"))
'''
async def test():
    async with client:
        result = await client.call_tool("create_to_do", {
            "to_do": {
                "title": "Buy milk",
                "description": "2%",
                "starting_time": "09:00",
                "ending_time": "09:30"
            }
        })
        print(result)

asyncio.run(test())
