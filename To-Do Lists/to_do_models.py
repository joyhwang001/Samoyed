"""Define the validated to-do model and domain-specific errors."""

from datetime import date, time

from pydantic import BaseModel, field_validator, model_validator


class To_Do(BaseModel):
    title: str
    description: str | None = None
    schedule_date: date
    starting_time: time
    ending_time: time
    started: bool = False
    finished: bool = False

    @field_validator("starting_time", "ending_time")
    @classmethod
    def time_must_include_timezone(cls, value: time) -> time:
        """Reject clock times that do not identify their UTC offset."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("time must include a timezone offset")
        return value

    @model_validator(mode="after")
    def ending_must_follow_starting(self) -> "To_Do":
        """Reject schedules whose ending time is not later than their starting time."""
        if self.ending_time <= self.starting_time:
            raise ValueError("ending_time must be later than starting_time")
        return self


class DuplicateToDoError(Exception):
    """Report another item with the same title, date, and starting time."""

    def __init__(self, existing: To_Do):
        self.existing = existing
        super().__init__(
            "A to-do item with that title, schedule date, and starting time already exists"
        )
