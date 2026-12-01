"""The plan page's figures use the planner's resolved names (C5)."""

from fastapi.testclient import TestClient

from tests.acceptance.helpers import link_provider, page, post_plan
from tests.fakes.fake_llm import FakeClassifier
from tests.fakes.fake_mealie import FakeMealie

TIMES = chr(0xD7)


def _library(fake_mealie: FakeMealie) -> None:
    fake_mealie.add_recipe("Recipe E", ["2 chicken breasts, diced", "rice"])
    fake_mealie.add_recipe("Recipe F", ["chicken breast", "broccoli"])


def test_canonical_names_merge_in_the_plan_figures(
    logged_in_client: TestClient, fake_mealie: FakeMealie, fake_classifier: FakeClassifier
) -> None:
    _library(fake_mealie)
    fake_classifier.label("chicken breast", "chicken breast", perishable=True)
    link_provider(logged_in_client)

    response = post_plan(logged_in_client, days=2)

    doc = page(response)
    assert doc.text("summary-to-buy") == "3"
    assert f"chicken breast {TIMES}2" in response.text


def test_without_a_provider_the_raw_keys_are_used(
    logged_in_client: TestClient, fake_mealie: FakeMealie
) -> None:
    _library(fake_mealie)

    response = post_plan(logged_in_client, days=2)

    assert page(response).text("summary-to-buy") == "4"
    assert f"chicken breast {TIMES}2" not in response.text
