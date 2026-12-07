"""PRD 009 feature 1: browser tests launch a sandbox-safe browser when FACTORY_SANDBOX is set.

The behaviour is test setup, so its public surface is the two fixtures ADR-024 names. Each test
runs an inner pytest session that uses them from ``tests.browser.conftest`` with the shared
stand-in ``launch_browser``, so no Chromium starts. The inner session is a subprocess because
pytest-playwright cannot run one pytest session inside another's test.
"""

import json
from pathlib import Path
from typing import Any

import pytest

from tests.fakes.fake_browser import LAUNCH_RECORD

pytest_plugins = ["pytester"]

PROJECT_ROOT = Path(__file__).parents[2]

INNER_CONFTEST = """
from tests.browser.conftest import browser, browser_type_launch_args
from tests.fakes.fake_browser import launch_browser
"""

TWO_BROWSER_TESTS = """
SEEN = []


def test_first(browser):
    SEEN.append(browser)
    assert not browser.closed


def test_second(browser):
    assert browser is {relation} SEEN[0]
    assert SEEN[0].closed is {first_closed}
    assert not browser.closed
"""


def run_two_browser_tests(
    pytester: pytest.Pytester,
    monkeypatch: pytest.MonkeyPatch,
    *,
    shared: bool,
    options: tuple[str, ...] = (),
) -> list[dict[str, Any]]:
    """Run two inner tests in a row and return the record of the browsers that were launched."""
    monkeypatch.setenv("PYTHONPATH", str(PROJECT_ROOT))
    pytester.makeconftest(INNER_CONFTEST)
    pytester.makepyfile(
        TWO_BROWSER_TESTS.format(relation="" if shared else "not", first_closed=not shared)
    )
    result = pytester.runpytest_subprocess(*options)
    result.assert_outcomes(passed=2)
    record = (pytester.path / LAUNCH_RECORD).read_text(encoding="utf-8")
    launched: list[dict[str, Any]] = json.loads(record)
    return launched


@pytest.mark.skip(reason="pending: F56 sandbox-safe browser")
def test_f56_sandboxed_launch_options_include_single_process(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PRD 009 F1: with FACTORY_SANDBOX=1 the launch options include --single-process."""
    monkeypatch.setenv("FACTORY_SANDBOX", "1")

    launched = run_two_browser_tests(
        pytester, monkeypatch, shared=False, options=("--headed", "--slowmo=5")
    )

    for browser in launched:
        assert browser["options"]["args"].count("--single-process") == 1
        # Added to the plugin's own options, not put in their place.
        assert browser["options"]["headless"] is False
        assert browser["options"]["slow_mo"] == 5


@pytest.mark.skip(reason="pending: F56 sandbox-safe browser")
@pytest.mark.parametrize("value", [None, "0"])
def test_f56_unsandboxed_launch_options_do_not_include_single_process(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch, value: str | None
) -> None:
    """PRD 009 F1: unset, the launch options don't include --single-process."""
    if value is None:
        monkeypatch.delenv("FACTORY_SANDBOX", raising=False)
    else:
        monkeypatch.setenv("FACTORY_SANDBOX", value)

    launched = run_two_browser_tests(pytester, monkeypatch, shared=True)

    assert "--single-process" not in launched[0]["options"].get("args", [])


@pytest.mark.skip(reason="pending: F56 sandbox-safe browser")
def test_f56_sandboxed_tests_each_get_their_own_browser(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PRD 009 F1: with FACTORY_SANDBOX=1, two tests in a row each get a different browser, and
    the first is closed when its test ends."""
    monkeypatch.setenv("FACTORY_SANDBOX", "1")

    launched = run_two_browser_tests(pytester, monkeypatch, shared=False)

    assert [browser["closed"] for browser in launched] == [True, True]


@pytest.mark.skip(reason="pending: F56 sandbox-safe browser")
def test_f56_unsandboxed_tests_share_one_browser(
    pytester: pytest.Pytester, monkeypatch: pytest.MonkeyPatch
) -> None:
    """PRD 009 F1: when FACTORY_SANDBOX is unset, the tests use the usual shared browser."""
    monkeypatch.delenv("FACTORY_SANDBOX", raising=False)

    launched = run_two_browser_tests(pytester, monkeypatch, shared=True)

    assert [browser["closed"] for browser in launched] == [True]
