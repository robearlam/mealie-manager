"""Clock abstraction so "today" is injectable."""

from datetime import UTC, date, datetime
from typing import Protocol


class Clock(Protocol):
    """Source of the current date and time."""

    def today(self) -> date: ...

    def now(self) -> datetime: ...


class SystemClock:
    """The real clock: ``now()`` is UTC, ``today()`` is the local date (``TZ``, ADR-019)."""

    def now(self) -> datetime:
        return datetime.now(UTC)

    def today(self) -> date:
        return self.now().astimezone().date()


class FixedClock:
    """A clock frozen at midnight UTC on one day (a Monday by default)."""

    def __init__(self, day: date = date(2026, 11, 30)) -> None:
        self._day = day

    def today(self) -> date:
        return self._day

    def now(self) -> datetime:
        return datetime(self._day.year, self._day.month, self._day.day, tzinfo=UTC)
