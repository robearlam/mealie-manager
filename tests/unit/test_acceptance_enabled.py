"""Every milestone-1 acceptance test is enabled and carries no pending marker."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_every_m1_acceptance_test_is_enabled_and_not_skipped() -> None:
    manifest = tomllib.loads((ROOT / "factory/backlog/acceptance.toml").read_text("utf-8"))
    m1 = [entry for entry in manifest["test"] if entry.get("milestone") == "M1"]

    assert m1
    for entry in m1:
        assert entry["enabled"] is True, entry["id"]
        source = (ROOT / entry["path"]).read_text("utf-8")
        assert "pytest.mark.skip" not in source, entry["id"]
