"""Mount an in-memory to-do MCP server inside a FastAPI application."""

from fastmcp import FastMCP
from fastapi import FastAPI, HTTPException
from mcp.types import ToolAnnotations
#from fastapi.encoders import jsonable_encoder
import mcp
from pydantic import BaseModel, EmailStr

# Create MCP server
mcp = FastMCP("To Do List MCP Server", instructions="Make and use a to-do list mounted on an API.")

to_do_list = {}

class To_Do(BaseModel):
    title: str
    description: str | None = None
    starting_time: str
    ending_time: str
    started: bool = False
    finished: bool = False

@mcp.tool(annotations=ToolAnnotations(idempotentHint=True))
async def create_to_do(to_do: To_Do) -> To_Do:
    """Make a new To-Do item."""
    to_do_list.update({to_do.title: to_do}) #to do lists with same title will be overwritten
    return to_do

@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def get_to_do(item_name: str) -> To_Do:
    """See a To-Do item."""
    try:
        return to_do_list[item_name]
    except KeyError:
        raise HTTPException(status_code=404, detail="To do item not found")

@mcp.tool(annotations=ToolAnnotations(idempotentHint=True))
async def update_to_do(item_name: str, replacing_item: str, replacing_value: str) -> To_Do:
    """Update a To-Do item."""
    this_to_do_model = to_do_list[item_name]
    update_data = this_to_do_model.model_dump()
    if replacing_item in update_data:
        if type(update_data[replacing_item]) == bool:
            if replacing_value == "false" or replacing_value == "False":
                update_data[replacing_item] = False
            elif replacing_value == "true" or replacing_value == "True":
                update_data[replacing_item] = True
            else:
                raise HTTPException(status_code=400, detail="Invalid boolean value")
        else:
            update_data[replacing_item] = replacing_value
    else:
        raise HTTPException(status_code=400, detail="Field not found in To Do item")
    to_do_list[item_name] = To_Do(**update_data)
    if replacing_item == "title":
        to_do_list[replacing_value] = to_do_list.pop(item_name)
        return to_do_list[replacing_value]
    return to_do_list[item_name]

@mcp.tool(annotations=ToolAnnotations(destructiveHint=True))
async def delete_to_do(item_name: str) -> str:
    """Delete a To-Do item."""
    try:
        del to_do_list[item_name]
        return f"'{item_name}' removed from the schedule."
    except KeyError:
        raise HTTPException(status_code=404, detail="To do item not found")



# Create ASGI app from MCP server
mcp_app = mcp.http_app(path='/mcp')

# Key: Pass lifespan to FastAPI
app = FastAPI(title="To-Do list API", lifespan=mcp_app.lifespan)

# Mount the MCP server
app.mount("/to-do", mcp_app)

# Now: API at /products/*, MCP at /analytics/mcp/
