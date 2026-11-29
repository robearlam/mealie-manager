from datetime import UTC, date, timedelta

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
    assert SystemClock().today() in {now.date(), now.date() + timedelta(days=1)}


def test_clocks_satisfy_protocol() -> None:
    clocks: list[Clock] = [FixedClock(), SystemClock()]
    assert all(isinstance(c.today(), date) for c in clocks)
