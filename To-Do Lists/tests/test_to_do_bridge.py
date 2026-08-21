"""Test the MCP bridge's exposed tools and request parameter handling."""

import os
import sys
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient


TO_DO_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TO_DO_DIRECTORY))

import to_do_bridge


class ToDoBridgeTests(unittest.IsolatedAsyncioTestCase):
    async def test_exposes_only_to_do_tools(self) -> None:
        tools = await to_do_bridge.mcp.list_tools()

        self.assertEqual(
            {tool.name for tool in tools},
            {
                "create_in_to_do",
                "list_to_do",
                "get_from_to_do",
                "replace_in_to_do",
                "update_in_to_do",
                "delete_from_to_do",
            },
        )

    async def test_title_only_lookup_omits_empty_time_filters(self) -> None:
        response = MagicMock()
        response.json.return_value = {"title": "Buy milk"}
        client = MagicMock()
        client.get = AsyncMock(return_value=response)
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)

        with patch.object(to_do_bridge, "to_do_client", return_value=client):
            await to_do_bridge.mcp.call_tool(
                "get_from_to_do",
                {"title": "Buy milk"},
            )

        client.get.assert_awaited_once_with(
            "/get_to_do/",
            params={"title": "Buy milk"},
        )

    async def test_create_without_a_date_defaults_to_local_today(self) -> None:
        response = MagicMock()
        response.json.return_value = {
            "title": "Buy milk",
            "schedule_date": "2026-08-10",
        }
        client = MagicMock()
        client.post = AsyncMock(return_value=response)
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)

        with (
            patch.object(to_do_bridge, "to_do_client", return_value=client),
            patch.object(
                to_do_bridge,
                "current_schedule_date",
                return_value=date(2026, 8, 10),
            ),
        ):
            await to_do_bridge.mcp.call_tool(
                "create_in_to_do",
                {
                    "title": "Buy milk",
                    "starting_time": "17:00:00+09:00",
                    "ending_time": "17:05:00+09:00",
                },
            )

        client.post.assert_awaited_once_with(
            "/make_to_do",
            json={
                "title": "Buy milk",
                "description": None,
                "schedule_date": "2026-08-10",
                "starting_time": "17:00:00+09:00",
                "ending_time": "17:05:00+09:00",
                "started": False,
                "finished": False,
            },
        )

    async def test_update_sends_new_api_parameter_names(self) -> None:
        response = MagicMock()
        response.json.return_value = {"title": "Buy milk", "finished": True}
        client = MagicMock()
        client.patch = AsyncMock(return_value=response)
        client.__aenter__ = AsyncMock(return_value=client)
        client.__aexit__ = AsyncMock(return_value=None)

        with patch.object(to_do_bridge, "to_do_client", return_value=client):
            await to_do_bridge.mcp.call_tool(
                "update_in_to_do",
                {
                    "title": "Buy milk",
                    "schedule_date": "2026-08-10",
                    "starting_time": "09:00:00+09:00",
                    "replacing_field": "finished",
                    "replacing_value": "true",
                },
            )

        client.patch.assert_awaited_once_with(
            "/update_to_do/",
            params={
                "title": "Buy milk",
                "replacing_field": "finished",
                "replacing_value": "true",
                "schedule_date": "2026-08-10",
                "starting_time": "09:00:00+09:00",
            },
        )

    def test_remote_access_is_disabled_by_default(self) -> None:
        with patch.dict(os.environ, {"SAMOYED_ENABLE_REMOTE_ACCESS": "false"}):
            self.assertIsNone(to_do_bridge.start_public_tunnel())

    def test_remote_access_waits_for_an_ngrok_token(self) -> None:
        environment = {
            "SAMOYED_ENABLE_REMOTE_ACCESS": "true",
            "NGROK_AUTHTOKEN": "",
        }
        with patch.dict(os.environ, environment, clear=True):
            self.assertFalse(to_do_bridge.remote_access_is_configured())

    def test_ngrok_hosts_reach_the_interface_and_mcp_authentication(self) -> None:
        headers = {"Host": "example.ngrok-free.dev"}
        initialize = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "test", "version": "1.0"},
            },
        }

        with TestClient(to_do_bridge.server_app) as client:
            interface = client.get("/", headers=headers)
            unauthorized_mcp = client.post(
                "/mcp",
                headers={
                    **headers,
                    "Accept": "application/json, text/event-stream",
                    "Content-Type": "application/json",
                },
                json=initialize,
            )

        self.assertEqual(interface.status_code, 200)
        self.assertEqual(unauthorized_mcp.status_code, 401)


if __name__ == "__main__":
    unittest.main()
