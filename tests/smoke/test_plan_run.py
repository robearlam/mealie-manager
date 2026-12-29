"""Live Make plan smoke test (ADR-017): a real Mealie and a real provider, run by hand.

Run it with::

    MEALIE_SMOKE_URL=... MEALIE_SMOKE_API_KEY=... OPENAI_API_KEY=... \\
        uv run pytest tests/smoke/test_plan_run.py -m smoke

``MEALIE_SMOKE_URL`` and ``MEALIE_SMOKE_API_KEY`` name the Mealie to read. Each provider case needs
its own key (``ANTHROPIC_API_KEY``, ``OPENAI_API_KEY`` or ``GEMINI_API_KEY``) and skips when any of
its three variables is unset.

The test makes real, billed calls, including classification of the whole Mealie library. It reads
the real Mealie and writes nothing to it. The app uses a temporary database with an empty allow
list, plans one dinner for tomorrow and expects at least one web suggestion.
It also reports, as a warning in the pytest summary, how many of Mealie's previews carried
nutrition figures (ADR-030); it does not fail when none did.
``factory/validate`` deselects it (``-m 'not smoke'``).
"""

import os
import re
import warnings
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from mealie_manager.clients.llm.registry import create_finder
from mealie_manager.clients.mealie import MealieClient
from mealie_manager.config import Settings
from mealie_manager.domain.modelchoice import choices
from mealie_manager.domain.models import Nutrition, ScrapePreview
from mealie_manager.main import create_app
from tests.acceptance.helpers import link_with_model, page, post_plan, set_password, suggestions

pytestmark = pytest.mark.smoke

PROVIDERS = {
    "anthropic": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
}


def _required(env_var: str) -> str:
    value = os.environ.get(env_var, "").strip()
    if not value:
        pytest.skip(f"{env_var} not set")
    return value


def _recommended_model(provider: str, key: str) -> str:
    found = choices(provider, create_finder(provider, key).list_models())
    assert found is not None, f"{provider}: the key lists no chat models"
    assert found.recommended is not None, f"{provider}: no recommended model"
    return found.recommended


def _connect_mealie(client: TestClient, base_url: str, api_key: str) -> None:
    set_password(client)
    client.post("/settings/mealie", data={"base_url": base_url, "api_key": api_key})
    assert page(client.get("/settings")).has("mealie-card"), "the Mealie connection was not saved"


def _record_preview_nutrition(monkeypatch: pytest.MonkeyPatch) -> list[Nutrition]:
    """Every real preview's nutrition, as the run scrapes it."""
    found: list[Nutrition] = []
    original = MealieClient.test_scrape

    def recording(self: MealieClient, url: str) -> ScrapePreview:
        preview = original(self, url)
        found.append(preview.nutrition)
        return preview

    monkeypatch.setattr(MealieClient, "test_scrape", recording)
    return found


@pytest.mark.parametrize("provider", PROVIDERS)
def test_make_plan_adds_a_web_suggestion(
    provider: str, tmp_path: Path, secret_key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    nutrition = _record_preview_nutrition(monkeypatch)
    mealie_url = _required("MEALIE_SMOKE_URL")
    mealie_key = _required("MEALIE_SMOKE_API_KEY")
    provider_key = _required(PROVIDERS[provider])
    # No overrides: the real clock, Mealie transport and provider adapters.
    app = create_app(Settings(secret_key=secret_key, data_dir=tmp_path / "data"))

    with TestClient(app) as client:
        _connect_mealie(client, mealie_url, mealie_key)
        model = _recommended_model(provider, provider_key)
        link_with_model(client, provider, model, provider_key)
        assert page(client.get("/settings")).text("provider-model") == f"Model: {model}"

        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        response = post_plan(client, start=tomorrow, days=1, meals=("dinner",))

    carried = sum(1 for n in nutrition if n.calories is not None or n.protein is not None)
    report = f"{provider}: {carried} of {len(nutrition)} previews carried nutrition"
    warnings.warn(report, stacklevel=1)
    label = f"{provider} model {model}"
    assert re.search(r"/plans/\d+$", str(response.url)), f"{label}: no plan was made"
    doc = page(response)
    statuses = [e.text for e in doc.elements if e.attrs.get("role") == "status"]
    assert suggestions(doc), f"{label}: no web suggestion; page status: {statuses}"
