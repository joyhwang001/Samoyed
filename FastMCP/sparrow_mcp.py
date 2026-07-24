import httpx
from fastmcp import FastMCP
from mcp.types import ToolAnnotations

def params(q: str = "*:*") -> dict:
    return {
        "q": q,
        "ranges": "20260708 TO 20260708",
        "indent": "true",
        "collection": "FW_20260708",
        "wt": "json",
        "client.id": "solr_ui"
    }

mcp = FastMCP("Sparrow MCP", instructions="Fetch data from the Sparrow API.")

sparrow_url = "http://218.49.112.87:8983/solr/select"

@mcp.tool(annotations=ToolAnnotations(idempotent=True))
def fetch_FW_20260708(q: str = "*:*") -> dict:
    """Fetch data from the FW_20260708 collection in the Sparrow API."""
    with httpx.Client() as client:
        response = client.get(sparrow_url, params=params(q))
        return response.json()

if __name__ == "__main__":
    mcp.run()

'''
@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def get_from_to_do(item_name: str) -> dict:
    with httpx.Client() as client:
        response = client.get(url+"/get_to_do/", params={"item_name": item_name})
        return response.json()
    
@mcp.tool(annotations=ToolAnnotations(destructiveHint=True))
def delete_from_to_do(item_name: str) -> dict:
    with httpx.Client() as client:
        response = client.delete(url+"/delete_to_do/", params={"item_name": item_name})
        return response.json()

@mcp.tool()
def get_placeholder(item_id: int=1) -> dict:
    with httpx.Client() as client:
        response = client.get("https://jsonplaceholder.typicode.com/posts/"+str(item_id))
        return response.json()
'''
