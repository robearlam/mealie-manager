"""Change PRD 006, C6: the default start date is tomorrow by the server's local date (``TZ``).

The clock is a ``SystemClock`` with a fixed ``now()``, so "today" is worked out the real way.
"""

import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime

import pytest

from mealie_manager.clock import SystemClock
from tests.acceptance.helpers import page, set_password

# 2026-12-04 08:00 in Sydney.
INSTANT = datetime(2026, 12, 3, 21, 0, tzinfo=UTC)


class _InstantClock(SystemClock):
    def now(self) -> datetime:
        return INSTANT


@pytest.fixture
def set_tz() -> Iterator[Callable[[str], None]]:
    with pytest.MonkeyPatch.context() as patch:

        def apply(name: str) -> None:
            patch.setenv("TZ", name)
            time.tzset()

        yield apply
    time.tzset()


@pytest.mark.skip(reason="pending: F45 local start date")
@pytest.mark.parametrize(
    ("zone", "start"), [("Australia/Sydney", "2026-12-05"), ("UTC", "2026-12-04")]
)
def test_f45_default_start_follows_the_local_date(app, client, set_tz, zone, start):
    """PRD C6: ``TZ=Australia/Sydney`` at 2026-12-04 08:00 local (2026-12-03 21:00 UTC) → the
    start date defaults to 2026-12-05. UTC → today's behaviour."""
    set_tz(zone)
    app.state.clock = _InstantClock()
    set_password(client)

    form = page(client.get("/"))

    assert form.named("input", "start")[0].get("value") == start
