"""Persist and query individual to-do objects using SQLite."""

import os
import json
import sqlite3
from contextlib import closing
from datetime import date, datetime, time
from pathlib import Path

from to_do_models import DuplicateToDoError, To_Do


class ToDoStore:
    """Store individual to-do objects and persist them in a SQLite database."""

    def __init__(self, database_path: Path) -> None:
        self.database_path = database_path
        self.items: list[To_Do] = []
        self._initialize_database()
        self._load_items()

    def _initialize_database(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.database_path)) as database, database:
            database.execute(
                """
                CREATE TABLE IF NOT EXISTS to_do_items (
                    position INTEGER PRIMARY KEY,
                    item_json TEXT NOT NULL
                )
                """
            )

    def _load_items(self) -> None:
        with closing(sqlite3.connect(self.database_path)) as database:
            rows = database.execute(
                "SELECT item_json FROM to_do_items ORDER BY position"
            ).fetchall()
        migrated_legacy_item = False
        loaded_items = []
        for (item_json,) in rows:
            item_data = json.loads(item_json)
            if "schedule_date" not in item_data:
                starting_datetime = datetime.fromisoformat(item_data["starting_time"])
                ending_datetime = datetime.fromisoformat(item_data["ending_time"])
                item_data["schedule_date"] = starting_datetime.date().isoformat()
                item_data["starting_time"] = starting_datetime.timetz().isoformat()
                item_data["ending_time"] = ending_datetime.timetz().isoformat()
                migrated_legacy_item = True
            loaded_items.append(To_Do.model_validate(item_data))
        self.items = loaded_items
        if migrated_legacy_item:
            self._save_items()

    def refresh(self) -> None:
        """Reload items written by another API or MCP process."""
        self._load_items()

    def _save_items(self) -> None:
        rows = [
            (position, item.model_dump_json())
            for position, item in enumerate(self.items)
        ]
        with closing(sqlite3.connect(self.database_path)) as database, database:
            database.execute("DELETE FROM to_do_items")
            database.executemany(
                "INSERT INTO to_do_items (position, item_json) VALUES (?, ?)",
                rows,
            )

    def find(
        self,
        title: str,
        schedule_date: date | None = None,
        starting_time: time | None = None,
        ending_time: time | None = None,
    ) -> list[To_Do]:
        matches = [
            item for item in self.items if item.title.casefold() == title.casefold()
        ]
        if schedule_date is not None:
            matches = [item for item in matches if item.schedule_date == schedule_date]
        if starting_time is not None:
            matches = [item for item in matches if item.starting_time == starting_time]
        if ending_time is not None:
            matches = [item for item in matches if item.ending_time == ending_time]
        return matches

    def conflicting_item(
        self,
        candidate: To_Do,
        excluding: To_Do | None = None,
    ) -> To_Do | None:
        """Find another item with the same title, date, and starting time."""
        for item in self.find(
            candidate.title,
            candidate.schedule_date,
            candidate.starting_time,
        ):
            if item is not excluding:
                return item
        return None

    def add(self, item: To_Do) -> None:
        self.refresh()
        existing = self.conflicting_item(item)
        if existing is not None:
            raise DuplicateToDoError(existing)
        self.items.append(item)
        try:
            self._save_items()
        except Exception:
            self.items.pop()
            raise

    def replace(self, existing: To_Do, replacement: To_Do) -> None:
        conflict = self.conflicting_item(replacement, excluding=existing)
        if conflict is not None:
            raise DuplicateToDoError(conflict)

        for index, item in enumerate(self.items):
            if item is existing:
                self.items[index] = replacement
                try:
                    self._save_items()
                except Exception:
                    self.items[index] = existing
                    raise
                return
        raise ValueError("The existing to-do item is no longer in the store")

    def remove(self, item_to_remove: To_Do) -> None:
        for index, item in enumerate(self.items):
            if item is item_to_remove:
                self.items.pop(index)
                try:
                    self._save_items()
                except Exception:
                    self.items.insert(index, item_to_remove)
                    raise
                return
        raise ValueError("The to-do item is no longer in the store")


database_path = Path(
    os.environ.get(
        "SAMOYED_TO_DO_DATABASE_PATH",
        Path(__file__).with_name("to_do.sqlite3"),
    )
)
