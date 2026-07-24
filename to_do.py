from typing import Annotated

from fastapi import FastAPI, HTTPException, Depends
#from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel

app = FastAPI()

async def common_parameters(q: str | None = None, skip: int = 0, limit: int = 100):
    return {"q": q, "skip": skip, "limit": limit}

CommonsDependency = Annotated[dict, Depends(common_parameters)]

@app.get("/items/")
async def read_items(commons: CommonsDependency):
    return commons

@app.get("/users/")
async def read_users(commons: CommonsDependency):
    return commons



to_do_list = {}

class To_Do(BaseModel):
    title: str
    description: str | None = None
    starting_time: str
    ending_time: str
    started: bool = False
    finished: bool = False

@app.post("/make_to_do")
async def create_to_do(to_do: To_Do):
    to_do_list.update({to_do.title: to_do}) #to do lists with same title will be overwritten
    return to_do

@app.get("/get_to_do/")
async def get_to_do(item_name: str):
    try:
        return to_do_list[item_name]
    except KeyError:
        raise HTTPException(status_code=404, detail="To do item not found")

@app.patch("/update_to_do/")
async def update_to_do(item_name: str, replacing_item: str, replacing_value: str):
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

@app.delete("/delete_to_do/")
async def delete_to_do(item_name: str):
    try:
        del to_do_list[item_name]
        return {"message": f"'{item_name}' removed from the schedule."}
    except KeyError:
        raise HTTPException(status_code=404, detail="To do item not found")

