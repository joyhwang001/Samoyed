"""Test the to-do API's creation, lookup, replacement, update, and deletion rules."""

import os
import json
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from datetime import datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient


TO_DO_DIRECTORY = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(TO_DO_DIRECTORY))

import to_do


def korea_clock(clock_time: str) -> str:
    """Build a timezone-aware clock time in Korea."""
    return f"{clock_time}:00+09:00"


class ToDoApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.original_store = to_do.to_do_list
        self.original_api_key = os.environ.get(to_do.API_KEY_ENVIRONMENT_VARIABLE)
        os.environ[to_do.API_KEY_ENVIRONMENT_VARIABLE] = "test-api-key"
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "test.sqlite3"
        to_do.to_do_list = to_do.ToDoStore(self.database_path)
        self.client = TestClient(
            to_do.app,
            headers={"X-API-Key": "test-api-key"},
        )

    def tearDown(self) -> None:
        to_do.to_do_list = self.original_store
        if self.original_api_key is None:
            os.environ.pop(to_do.API_KEY_ENVIRONMENT_VARIABLE, None)
        else:
            os.environ[to_do.API_KEY_ENVIRONMENT_VARIABLE] = self.original_api_key
        self.temporary_directory.cleanup()

    def make_item(
        self,
        title: str = "Buy milk",
        schedule_date: str = "2026-08-10",
        starting_time: str = "09:00",
        ending_time: str | None = None,
    ) -> dict:
        if ending_time is None:
            start = datetime.strptime(starting_time, "%H:%M")
            ending_time = (start + timedelta(minutes=30)).strftime("%H:%M")
        return {
            "title": title,
            "description": None,
            "schedule_date": schedule_date,
            "starting_time": korea_clock(starting_time),
            "ending_time": korea_clock(ending_time),
            "started": False,
            "finished": False,
        }

    def test_create_and_list_item(self) -> None:
        item = self.make_item()

        self.assertEqual(self.client.post("/make_to_do", json=item).status_code, 200)
        self.assertEqual(self.client.get("/to_do/").json(), [item])

    def test_duplicate_title_and_starting_time_is_rejected(self) -> None:
        item = self.make_item()
        self.client.post("/make_to_do", json=item)

        response = self.client.post("/make_to_do", json=item)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json()["detail"]["existing_to_do"], item)

    def test_same_title_and_time_are_allowed_on_different_dates(self) -> None:
        first = self.make_item(schedule_date="2026-08-10")
        second = self.make_item(schedule_date="2026-08-11")

        self.assertEqual(self.client.post("/make_to_do", json=first).status_code, 200)
        self.assertEqual(self.client.post("/make_to_do", json=second).status_code, 200)
        self.assertEqual(self.client.get("/to_do/").json(), [first, second])

    def test_title_only_lookup_reports_ambiguous_matches(self) -> None:
        self.client.post("/make_to_do", json=self.make_item(starting_time="09:00"))
        self.client.post("/make_to_do", json=self.make_item(starting_time="10:00"))

        response = self.client.get("/get_to_do/", params={"title": "BUY MILK"})

        self.assertEqual(response.status_code, 409)
        self.assertEqual(len(response.json()["detail"]["matches"]), 2)

    def test_time_filter_selects_one_matching_item(self) -> None:
        expected = self.make_item(starting_time="09:00")
        self.client.post("/make_to_do", json=expected)
        self.client.post("/make_to_do", json=self.make_item(starting_time="10:00"))

        response = self.client.get(
            "/get_to_do/",
            params={
                "title": "Buy milk",
                "schedule_date": "2026-08-10",
                "starting_time": korea_clock("09:00"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_update_changes_only_the_selected_item(self) -> None:
        self.client.post("/make_to_do", json=self.make_item(starting_time="09:00"))
        untouched = self.make_item(starting_time="10:00")
        self.client.post("/make_to_do", json=untouched)

        response = self.client.patch(
            "/update_to_do/",
            params={
                "title": "Buy milk",
                "schedule_date": "2026-08-10",
                "starting_time": korea_clock("09:00"),
                "replacing_field": "finished",
                "replacing_value": "true",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["finished"])
        self.assertEqual(
            self.client.get(
                "/get_to_do/",
                params={
                    "title": "Buy milk",
                    "schedule_date": "2026-08-10",
                    "starting_time": korea_clock("10:00"),
                },
            ).json(),
            untouched,
        )

    def test_replace_requires_an_existing_title_and_starting_time(self) -> None:
        original = self.make_item()
        replacement = {**original, "description": "Confirmed replacement"}
        self.client.post("/make_to_do", json=original)

        response = self.client.put("/replace_to_do/", json=replacement)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), replacement)
        self.assertEqual(self.client.get("/to_do/").json(), [replacement])

    def test_delete_removes_only_the_selected_item(self) -> None:
        self.client.post("/make_to_do", json=self.make_item(starting_time="09:00"))
        remaining = self.make_item(starting_time="10:00")
        self.client.post("/make_to_do", json=remaining)

        response = self.client.delete(
            "/delete_to_do/",
            params={
                "title": "Buy milk",
                "schedule_date": "2026-08-10",
                "starting_time": korea_clock("09:00"),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/to_do/").json(), [remaining])

    def test_rejects_invalid_or_timezone_less_times(self) -> None:
        invalid = self.make_item()
        invalid["starting_time"] = "tomorrow morning"
        timezone_less = self.make_item()
        timezone_less["starting_time"] = "09:00:00"

        self.assertEqual(self.client.post("/make_to_do", json=invalid).status_code, 422)
        self.assertEqual(
            self.client.post("/make_to_do", json=timezone_less).status_code,
            422,
        )

    def test_rejects_an_ending_time_before_the_starting_time(self) -> None:
        item = self.make_item(starting_time="10:00", ending_time="09:00")

        response = self.client.post("/make_to_do", json=item)

        self.assertEqual(response.status_code, 422)

    def test_items_are_reloaded_from_sqlite(self) -> None:
        item = self.make_item()
        self.client.post("/make_to_do", json=item)

        reloaded_store = to_do.ToDoStore(self.database_path)

        self.assertEqual(
            [saved.model_dump(mode="json") for saved in reloaded_store.items],
            [item],
        )

    def test_list_endpoint_sees_items_written_by_another_process(self) -> None:
        outside_process_store = to_do.ToDoStore(self.database_path)
        item = self.make_item(title="Written elsewhere")
        outside_process_store.add(to_do.To_Do.model_validate(item))

        response = self.client.get("/to_do/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [item])

    def test_stale_process_does_not_overwrite_another_process_items(self) -> None:
        first_process = to_do.ToDoStore(self.database_path)
        second_process = to_do.ToDoStore(self.database_path)
        first_item = self.make_item(title="First process")
        second_item = self.make_item(title="Second process", starting_time="10:00")

        first_process.add(to_do.To_Do.model_validate(first_item))
        second_process.add(to_do.To_Do.model_validate(second_item))
        reloaded = to_do.ToDoStore(self.database_path)

        self.assertEqual(
            [item.model_dump(mode="json") for item in reloaded.items],
            [first_item, second_item],
        )

    def test_legacy_datetime_items_are_migrated(self) -> None:
        legacy_item = {
            "title": "Old format",
            "description": None,
            "starting_time": "2026-08-12T09:00:00+09:00",
            "ending_time": "2026-08-12T09:30:00+09:00",
            "started": False,
            "finished": False,
        }
        with closing(sqlite3.connect(self.database_path)) as database, database:
            database.execute(
                "INSERT INTO to_do_items (position, item_json) VALUES (?, ?)",
                (0, json.dumps(legacy_item)),
            )

        migrated_store = to_do.ToDoStore(self.database_path)
        migrated = migrated_store.items[0].model_dump(mode="json")

        self.assertEqual(migrated["schedule_date"], "2026-08-12")
        self.assertEqual(migrated["starting_time"], "09:00:00+09:00")

    def test_rejects_a_missing_or_invalid_api_key(self) -> None:
        unauthenticated_client = TestClient(to_do.app)

        missing = unauthenticated_client.get("/to_do/")
        invalid = unauthenticated_client.get(
            "/to_do/",
            headers={"X-API-Key": "wrong-key"},
        )

        self.assertEqual(missing.status_code, 401)
        self.assertEqual(invalid.status_code, 401)

    def test_mobile_interface_is_public_but_to_do_data_is_private(self) -> None:
        unauthenticated_client = TestClient(to_do.app)

        interface = unauthenticated_client.get("/")
        script = unauthenticated_client.get("/static/app.js")
        private_data = unauthenticated_client.get("/to_do/")

        self.assertEqual(interface.status_code, 200)
        self.assertIn("My little schedule", interface.text)
        self.assertEqual(script.status_code, 200)
        self.assertEqual(private_data.status_code, 401)

    def test_chatgpt_action_schema_uses_the_current_public_address(self) -> None:
        unauthenticated_client = TestClient(to_do.app)

        response = unauthenticated_client.get("/chatgpt-openapi.json")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["servers"], [{"url": "http://testserver"}])
        self.assertIn("APIKeyHeader", response.json()["components"]["securitySchemes"])


if __name__ == "__main__":
    unittest.main()
