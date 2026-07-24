import httpx
from fastmcp import FastMCP
from mcp.types import ToolAnnotations

mcp = FastMCP("To Do List Bridge", instructions="Bridge to the To Do List API Server.")

url = "http://127.0.0.1:8000"

@mcp.tool(annotations=ToolAnnotations(idempotent=True))
def create_in_to_do(title: str, starting_time: str, ending_time: str, description: str = "N/A", started: bool = False, finished: bool = False) -> dict:
    make_request = {
    "title": title,
    "description": description,
    "starting_time": starting_time,
    "ending_time": ending_time,
    "started": started,
    "finished": finished
    }
    with httpx.Client() as client:
        response = client.post(f"{url}/make_to_do", json=make_request)
        return response.json()

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
def get_from_to_do(item_name: str) -> dict:
    with httpx.Client() as client:
        response = client.get(url+"/get_to_do/", params={"item_name": item_name})
        return response.json()

@mcp.tool(annotations=ToolAnnotations(idempotent=True))
def update_in_to_do(item_name: str, replacing_item: str, replacing_value: str) -> dict:
    params={
        "item_name": item_name,
        "replacing_item":replacing_item,
        "replacing_value":replacing_value
    }
    with httpx.Client() as client:
        response = client.patch(url+"/update_to_do/", params=params)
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

@mcp.tool()
def fetch_dog() -> dict:
    with httpx.Client() as client:
        response = client.get("https://dog.ceo/api/breeds/image/random")
        return response.json()

if __name__ == "__main__":
    mcp.run()