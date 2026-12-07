"""Stand-in for Playwright's browser launch, for tests of the browser-test setup (ADR-024).

An inner pytest session imports ``launch_browser`` from here, in place of pytest-playwright's
fixture, so no Chromium starts. When that session ends, every launch is written to
``LAUNCH_RECORD`` in its working directory: the options used and whether the browser was closed.
"""

import json
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

LAUNCH_RECORD = "launched.json"


class FakeBrowser:
    def __init__(self, launch_options: dict[str, Any]) -> None:
        self.launch_options = launch_options
        self.closed = False

    def close(self) -> None:
        self.closed = True


@pytest.fixture(scope="session")
def launch_browser(
    browser_type_launch_args: dict[str, Any],
) -> Iterator[Callable[..., FakeBrowser]]:
    """Like the plugin's: launch with the setup's options, overridden by any keyword given."""
    launched: list[FakeBrowser] = []

    def launch(**kwargs: Any) -> FakeBrowser:
        browser = FakeBrowser({**browser_type_launch_args, **kwargs})
        launched.append(browser)
        return browser

    yield launch
    # Torn down after the ``browser`` fixtures that depend on it, so closing has happened.
    record = [{"options": b.launch_options, "closed": b.closed} for b in launched]
    Path(LAUNCH_RECORD).write_text(json.dumps(record), encoding="utf-8")
