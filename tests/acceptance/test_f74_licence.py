"""PRD 013 feature 5: the MIT licence."""

import pytest

from tests.acceptance.deploy_helpers import ROOT


@pytest.mark.skip(reason="pending: F74 MIT licence")
def test_f74_licence_is_mit_and_held_by_robearlam() -> None:
    """PRD 013 F5: "LICENSE starts with MIT License and contains Copyright (c) 2026
    robearlam"."""
    text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    words = " ".join(text.split())

    assert text.startswith("MIT License")
    assert "Copyright (c) 2026 robearlam" in text
    assert "Permission is hereby granted, free of charge" in words
    assert 'THE SOFTWARE IS PROVIDED "AS IS"' in words
