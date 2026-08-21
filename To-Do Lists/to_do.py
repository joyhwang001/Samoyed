"""Expose the HTTP API and mobile interface for the persistent to-do list."""

from pathlib import Path
from datetime import date, time

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from to_do_auth import API_KEY_ENVIRONMENT_VARIABLE, require_api_key
from to_do_models import DuplicateToDoError, To_Do
from to_do_store import ToDoStore, database_path


app = FastAPI(title="Samoyed To-Do List")
api_router = APIRouter(dependencies=[Depends(require_api_key)])
to_do_list = ToDoStore(database_path)


def resolve_to_do(
    title: str,
    schedule_date: date | None = None,
    starting_time: time | None = None,
    ending_time: time | None = None,
) -> To_Do:
    """Return one matching item or explain why the request is missing or ambiguous."""
    to_do_list.refresh()
    matches = to_do_list.find(title, schedule_date, starting_time, ending_time)
    if not matches:
        raise HTTPException(status_code=404, detail="To-do item not found")
    if len(matches) > 1:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "Multiple to-do items match. Ask the user which date or time they mean.",
                "matches": [item.model_dump(mode="json") for item in matches],
            },
        )
    return matches[0]


@api_router.get("/to_do/")
async def list_to_do() -> list[To_Do]:
    to_do_list.refresh()
    return to_do_list.items


@api_router.post("/make_to_do")
async def create_to_do(to_do: To_Do) -> To_Do:
    try:
        to_do_list.add(to_do)
    except DuplicateToDoError as error:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "An item with that title, schedule date, and starting time already exists. Ask the user whether to replace it.",
                "existing_to_do": error.existing.model_dump(mode="json"),
            },
        )
    return to_do


@api_router.put("/replace_to_do/")
async def replace_to_do(replacement: To_Do) -> To_Do:
    """Replace the item with the replacement's title, date, and start after confirmation."""
    existing = resolve_to_do(
        replacement.title,
        replacement.schedule_date,
        replacement.starting_time,
    )
    to_do_list.replace(existing, replacement)
    return replacement


@api_router.get("/get_to_do/")
async def get_to_do(
    title: str,
    schedule_date: date | None = None,
    starting_time: time | None = None,
    ending_time: time | None = None,
) -> To_Do:
    return resolve_to_do(title, schedule_date, starting_time, ending_time)


@api_router.patch("/update_to_do/")
async def update_to_do(
    title: str,
    replacing_field: str,
    replacing_value: str,
    schedule_date: date | None = None,
    starting_time: time | None = None,
    ending_time: time | None = None,
) -> To_Do:
    existing = resolve_to_do(title, schedule_date, starting_time, ending_time)
    update_data = existing.model_dump()
    if replacing_field not in update_data:
        raise HTTPException(status_code=400, detail="Field not found in to-do item")

    if isinstance(update_data[replacing_field], bool):
        if replacing_value.casefold() == "true":
            update_data[replacing_field] = True
        elif replacing_value.casefold() == "false":
            update_data[replacing_field] = False
        else:
            raise HTTPException(status_code=400, detail="Invalid boolean value")
    else:
        update_data[replacing_field] = replacing_value

    updated = To_Do(**update_data)
    try:
        to_do_list.replace(existing, updated)
    except DuplicateToDoError as error:
        raise HTTPException(
            status_code=409,
            detail={
                "message": "This update would conflict with another item and was not applied.",
                "existing_to_do": error.existing.model_dump(mode="json"),
            },
        )
    return updated


@api_router.delete("/delete_to_do/")
async def delete_to_do(
    title: str,
    schedule_date: date | None = None,
    starting_time: time | None = None,
    ending_time: time | None = None,
) -> dict[str, str]:
    item = resolve_to_do(title, schedule_date, starting_time, ending_time)
    to_do_list.remove(item)
    return {
        "message": (
            f"'{item.title}' on {item.schedule_date} at {item.starting_time} "
            "was removed from the schedule."
        )
    }


static_directory = Path(__file__).with_name("static")
app.include_router(api_router)
app.mount("/static", StaticFiles(directory=static_directory), name="static")


@app.get("/", include_in_schema=False)
async def to_do_interface() -> FileResponse:
    """Serve the phone-friendly to-do interface without exposing its data."""
    return FileResponse(static_directory / "index.html")


@app.get("/health", include_in_schema=False)
async def health_check() -> dict[str, str]:
    """Report that the web process is ready to receive traffic."""
    return {"status": "ok"}


@app.get("/chatgpt-openapi.json", include_in_schema=False)
async def chatgpt_action_schema(request: Request) -> JSONResponse:
    """Expose an Action-ready schema using the service's current public address."""
    schema = app.openapi().copy()
    schema["servers"] = [{"url": str(request.base_url).rstrip("/")}]
    return JSONResponse(schema)
