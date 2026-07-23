from prefab_ui.app import PrefabApp
from prefab_ui.components import Column, Heading, Text, Badge, Row
from fastmcp import FastMCP
from fastmcp.tools import tool

mcp = FastMCP("My MCP Server", instructions="calculate")

@mcp.tool(app=True)
def greet(name: str) -> PrefabApp:
    """Greet someone with a visual card."""
    with Column(gap = 4, css_class="p-6") as view:
        Heading(f"Hello, {name}!")
        with Row(gap=2, align="center"):
            Text("Status")
            Badge("Greeted", variant="success")

    return PrefabApp(view=view)

@mcp.tool(name="multiply")
def multiply(a: float, b: float) -> float:
    """Multiply two numbers."""
    return a * b

@mcp.tool(name="divide")
def divide(a: float, b: float) -> float:
    return a / b

@mcp.tool(name="add")
def add(a: float, b: float) -> float:
    return a + b

@mcp.tool(name="subtract")
def subtract(a: float, b: float) -> float:
    return a - b

@mcp.resource("data://config")
def get_config() -> dict:
    return {"theme": "dark", "version": "1.0.0"}

@mcp.prompt
def analyze_data(data_points: list[float]) -> str:
    formatted_data = ", ".join(str(point) for point in data_points)
    return f"Analyzing the following data points: {formatted_data}"

if __name__ == "__main__":
    #mcp.run(transport="streamable-http", port=8000)
    mcp.run()