"""Run the to-do API and bridge its HTTP endpoints to MCP tools."""

import os
import secrets
import threading
import time
from datetime import date, datetime, time as clock_time
from pathlib import Path

import httpx
import uvicorn
from fastmcp import FastMCP
from fastmcp.server.auth import AccessToken, TokenVerifier
from mcp.types import ToolAnnotations
API_KEY_ENVIRONMENT_VARIABLE = "SAMOYED_TO_DO_API_KEY"
API_KEY_FILE = Path(__file__).with_name(".to_do_api_key")
PUBLIC_URL_FILE = Path(__file__).with_name(".to_do_public_url")


def remote_allowed_hosts() -> list[str]:
    """Return public host patterns accepted by the remote MCP server."""
    configured_hosts = os.environ.get("SAMOYED_ALLOWED_HOSTS", "")
    hosts = [host.strip() for host in configured_hosts.split(",") if host.strip()]
    return ["*.ngrok-free.dev", *hosts]


def load_or_create_api_key() -> str:
    """Load the API key from the environment or a private local file."""
    configured_key = os.environ.get(API_KEY_ENVIRONMENT_VARIABLE)
    if configured_key:
        return configured_key
    if API_KEY_FILE.exists():
        saved_key = API_KEY_FILE.read_text(encoding="utf-8").strip()
        if saved_key:
            os.environ[API_KEY_ENVIRONMENT_VARIABLE] = saved_key
            return saved_key

    generated_key = secrets.token_urlsafe(32)
    API_KEY_FILE.write_text(generated_key, encoding="utf-8")
    os.environ[API_KEY_ENVIRONMENT_VARIABLE] = generated_key
    return generated_key


api_key = load_or_create_api_key()

from to_do import app as to_do_app


class ApiKeyTokenVerifier(TokenVerifier):
    """Authenticate remote MCP clients with the existing private API key."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if not secrets.compare_digest(token, api_key):
            return None
        return AccessToken(
            token=token,
            client_id="samoyed-mobile",
            scopes=[],
        )

mcp = FastMCP(
    "To-Do List",
    instructions=(
        "Create, find, update, replace, and delete items in the user's to-do list. "
        "When the user does not name a date, omit schedule_date instead of guessing it; "
        "the server will use today's local date."
    ),
    auth=ApiKeyTokenVerifier(),
)

url = "http://to-do.local"
remote_url = "http://127.0.0.1:8000"


def to_do_client() -> httpx.AsyncClient:
    """Create an authenticated in-process client for the to-do API."""
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=to_do_app),
        base_url=url,
        headers={"X-API-Key": api_key},
    )


def current_schedule_date() -> date:
    """Return today's date in the computer's local timezone."""
    return datetime.now().astimezone().date()


def to_do_api_is_ready() -> bool:
    """Return whether the matching to-do API is accepting requests."""
    try:
        response = httpx.get(
            f"{remote_url}/to_do/",
            headers={"X-API-Key": api_key},
            timeout=0.5,
        )
        response.raise_for_status()
    except httpx.HTTPError:
        return False
    return True


def start_to_do_api() -> None:
    """Start the local to-do API when another instance is not already running."""
    if to_do_api_is_ready():
        return

    api_thread = threading.Thread(
        target=uvicorn.run,
        kwargs={
            "app": server_app,
            "host": "127.0.0.1",
            "port": 8000,
            "log_level": "warning",
        },
        daemon=True,
        name="to-do-api",
    )
    api_thread.start()

    for _ in range(50):
        if to_do_api_is_ready():
            return
        if not api_thread.is_alive():
            break
        time.sleep(0.1)

    raise RuntimeError(f"The to-do API could not start at {remote_url}")


def start_public_tunnel() -> str | None:
    """Optionally expose the authenticated API through an ngrok HTTPS address."""
    if os.environ.get("SAMOYED_ENABLE_REMOTE_ACCESS", "false").casefold() != "true":
        return None
    if not os.environ.get("NGROK_AUTHTOKEN"):
        raise RuntimeError("NGROK_AUTHTOKEN is required for remote access")

    import ngrok

    listener = ngrok.forward(8000, authtoken_from_env=True)
    public_url = listener.url()
    PUBLIC_URL_FILE.write_text(public_url, encoding="utf-8")
    return public_url


def remote_access_is_configured() -> bool:
    """Return whether remote access is enabled and has an ngrok token."""
    enabled = os.environ.get(
        "SAMOYED_ENABLE_REMOTE_ACCESS",
        "false",
    ).casefold() == "true"
    return enabled and bool(os.environ.get("NGROK_AUTHTOKEN"))


@mcp.tool()
async def create_in_to_do(
    title: str,
    starting_time: clock_time,
    ending_time: clock_time,
    schedule_date: date | None = None,
    description: str | None = None,
    started: bool = False,
    finished: bool = False,
) -> dict:
    """Create an item, defaulting to today only when the user did not specify a date."""
    resolved_schedule_date = schedule_date or current_schedule_date()
    make_request = {
        "title": title,
        "description": description,
        "schedule_date": resolved_schedule_date.isoformat(),
        "starting_time": starting_time.isoformat(),
        "ending_time": ending_time.isoformat(),
        "started": started,
        "finished": finished,
    }
    async with to_do_client() as client:
        response = await client.post("/make_to_do", json=make_request)
        return response.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def list_to_do() -> list[dict]:
    """See every to-do item currently in the list."""
    async with to_do_client() as client:
        response = await client.get("/to_do/")
        return response.json()


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True))
async def get_from_to_do(
    title: str,
    schedule_date: date | None = None,
    starting_time: clock_time | None = None,
    ending_time: clock_time | None = None,
) -> dict:
    params = {
        "title": title,
        "schedule_date": schedule_date.isoformat() if schedule_date is not None else None,
        "starting_time": starting_time.isoformat() if starting_time is not None else None,
        "ending_time": ending_time.isoformat() if ending_time is not None else None,
    }
    params = {name: value for name, value in params.items() if value is not None}
    async with to_do_client() as client:
        response = await client.get("/get_to_do/", params=params)
        return response.json()


@mcp.tool(annotations=ToolAnnotations(destructiveHint=True))
async def replace_in_to_do(
    title: str,
    schedule_date: date,
    starting_time: clock_time,
    ending_time: clock_time,
    description: str | None = None,
    started: bool = False,
    finished: bool = False,
) -> dict:
    replacement = {
        "title": title,
        "description": description,
        "schedule_date": schedule_date.isoformat(),
        "starting_time": starting_time.isoformat(),
        "ending_time": ending_time.isoformat(),
        "started": started,
        "finished": finished,
    }
    async with to_do_client() as client:
        response = await client.put("/replace_to_do/", json=replacement)
        return response.json()


@mcp.tool(annotations=ToolAnnotations(idempotentHint=True))
async def update_in_to_do(
    title: str,
    replacing_field: str,
    replacing_value: str,
    schedule_date: date | None = None,
    starting_time: clock_time | None = None,
    ending_time: clock_time | None = None,
) -> dict:
    params = {
        "title": title,
        "replacing_field": replacing_field,
        "replacing_value": replacing_value,
        "schedule_date": schedule_date.isoformat() if schedule_date is not None else None,
        "starting_time": starting_time.isoformat() if starting_time is not None else None,
        "ending_time": ending_time.isoformat() if ending_time is not None else None,
    }
    params = {name: value for name, value in params.items() if value is not None}
    async with to_do_client() as client:
        response = await client.patch("/update_to_do/", params=params)
        return response.json()


@mcp.tool(annotations=ToolAnnotations(destructiveHint=True))
async def delete_from_to_do(
    title: str,
    schedule_date: date | None = None,
    starting_time: clock_time | None = None,
    ending_time: clock_time | None = None,
) -> dict:
    params = {
        "title": title,
        "schedule_date": schedule_date.isoformat() if schedule_date is not None else None,
        "starting_time": starting_time.isoformat() if starting_time is not None else None,
        "ending_time": ending_time.isoformat() if ending_time is not None else None,
    }
    params = {name: value for name, value in params.items() if value is not None}
    async with to_do_client() as client:
        response = await client.delete("/delete_to_do/", params=params)
        return response.json()


mcp_http_app = mcp.http_app(
    path="/mcp",
    transport="streamable-http",
    stateless_http=True,
    json_response=True,
    allowed_hosts=remote_allowed_hosts(),
)
mcp_http_app.mount("/", to_do_app)
server_app = mcp_http_app


if __name__ == "__main__":
    if remote_access_is_configured():
        start_to_do_api()
        start_public_tunnel()
    mcp.run()
