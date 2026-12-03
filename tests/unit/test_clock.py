import time
from collections.abc import Callable, Iterator
from datetime import UTC, date, datetime, timedelta

import pytest

from mealie_manager.clock import Clock, FixedClock, SystemClock


def test_fixed_clock_defaults_to_2026_11_30() -> None:
    clock = FixedClock()
    assert clock.today() == date(2026, 11, 30)
    assert clock.today().weekday() == 0


def test_fixed_clock_now_is_aware_utc_midnight() -> None:
    now = FixedClock().now()
    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)
    assert now.date() == date(2026, 11, 30)


def test_system_clock_is_aware_utc() -> None:
    now = SystemClock().now()
    assert now.tzinfo == UTC
    day = timedelta(days=1)
    assert SystemClock().today() in {now.date() - day, now.date(), now.date() + day}


@pytest.fixture
def set_tz() -> Iterator[Callable[[str], None]]:
    with pytest.MonkeyPatch.context() as patch:

        def apply(name: str) -> None:
            patch.setenv("TZ", name)
            time.tzset()

        yield apply
    time.tzset()


@pytest.mark.parametrize(
    ("zone", "instant", "today"),
    [
        ("Australia/Sydney", datetime(2026, 12, 3, 21, 0, tzinfo=UTC), date(2026, 12, 4)),
        ("UTC", datetime(2026, 12, 3, 21, 0, tzinfo=UTC), date(2026, 12, 3)),
        ("America/Los_Angeles", datetime(2026, 12, 3, 3, 0, tzinfo=UTC), date(2026, 12, 2)),
    ],
)
def test_system_clock_today_is_the_local_date(
    set_tz: Callable[[str], None], zone: str, instant: datetime, today: date
) -> None:
    class InstantClock(SystemClock):
        def now(self) -> datetime:
            return instant

    set_tz(zone)
    clock = InstantClock()

    assert clock.today() == today
    assert clock.now() == instant
    assert clock.now().utcoffset() == timedelta(0)


def test_clocks_satisfy_protocol() -> None:
    clocks: list[Clock] = [FixedClock(), SystemClock()]
    assert all(isinstance(c.today(), date) for c in clocks)
