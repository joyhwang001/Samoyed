"""Run a minimal FastMCP server that provides a greeting tool."""

from fastmcp import FastMCP

mcp = FastMCP("My MCP Server")

@mcp.tool()
def hello(name: str) -> str:
    return f"Hello, {name}!"

if __name__ == "__main__":
    #mcp.run(transport="streamable-http", port=8000)
    mcp.run()
