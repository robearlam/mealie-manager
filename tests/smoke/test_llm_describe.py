"""Live smoke test of reading a plan description: real, billed API calls, run by hand.

A provider's test skips when its env var (``ANTHROPIC_API_KEY``, ``OPENAI_API_KEY`` or
``GEMINI_API_KEY``) is unset. It uses the model the app would recommend (ADR-014).
"""

from datetime import date

import pytest

from mealie_manager.clients.llm.registry import create_describer
from tests.smoke.test_llm_providers import PROVIDERS, _key, _recommended_model

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("provider", PROVIDERS)
def test_a_description_is_read_into_settings(provider: str) -> None:
    key = _key(provider)
    model = _recommended_model(provider, key)
    label = f"{provider} model {model}"

    found = create_describer(provider, key, model).describe_plan(
        "5 dinners for 2", date(2026, 12, 28)
    )

    assert found.settings.get("days") == 5, label
    meals = found.settings.get("meals")
    assert isinstance(meals, list), label
    assert "dinner" in meals, label
