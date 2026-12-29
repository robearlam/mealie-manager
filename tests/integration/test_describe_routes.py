"""``POST /plans/describe``, its service and the form around it (F81)."""

import logging
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from mealie_manager.services.describe import describe_plan
from mealie_manager.services.providers import ProviderService
from tests.acceptance.helpers import link_provider, link_with_model, page
from tests.fakes.fake_llm import FakeDescriber

_DATA: dict[str, Any] = {
    "start": "2027-01-05",
    "days": "4",
    "people": "3",
    "meals": ["dinner"],
    "leftovers": "none",
}


def _providers(app: FastAPI, session: Any) -> ProviderService:
    return ProviderService(
        session,
        app.state.settings.secret_key,
        app.state.finder_factory,
        app.state.classifier_factory,
        app.state.describer_factory,
    )


def test_a_linked_provider_without_a_model_leaves_the_box_disabled(
    logged_in_client: TestClient,
) -> None:
    link_with_model(logged_in_client, "anthropic", None)

    doc = page(logged_in_client.get("/"))

    assert doc.one("plan-description").disabled
    assert doc.one("describe-fill").disabled
    assert doc.has("describe-hint")


def test_with_a_model_the_box_is_enabled(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client)

    doc = page(logged_in_client.get("/"))

    assert not doc.one("plan-description").disabled
    assert not doc.one("describe-fill").disabled
    assert not doc.has("describe-hint")
    assert not doc.has("describe-status")


def test_the_first_element_of_the_form_is_a_hidden_make_plan_button(
    logged_in_client: TestClient,
) -> None:
    elements = page(logged_in_client.get("/")).elements
    form = next(i for i, e in enumerate(elements) if e.testid == "plan-form")
    hidden = elements[form + 1]
    (visible,) = [
        e
        for e in elements
        if e.tag == "button" and e.attrs.get("hx-post") == "/plans" and e is not hidden
    ]

    assert (hidden.tag, hidden.attrs["type"]) == ("button", "submit")
    assert (hidden.attrs["tabindex"], hidden.attrs["aria-hidden"]) == ("-1", "true")
    htmx = {name: value for name, value in visible.attrs.items() if name.startswith("hx-")}
    assert htmx == {name: value for name, value in hidden.attrs.items() if name.startswith("hx-")}


@pytest.mark.parametrize("description", ["", "  \r\n "])
def test_a_blank_description_makes_no_request(
    logged_in_client: TestClient, fake_describer: FakeDescriber, description: str
) -> None:
    link_provider(logged_in_client)

    response = logged_in_client.post("/plans/describe", data={**_DATA, "description": description})

    assert response.status_code == 200
    assert not page(response).has("describe-status")
    assert fake_describer.calls == []


def test_an_invalid_posted_value_is_shown_again(
    logged_in_client: TestClient, fake_describer: FakeDescriber
) -> None:
    link_provider(logged_in_client)
    fake_describer.answer({"people": 5})

    response = logged_in_client.post(
        "/plans/describe", data={**_DATA, "days": "99", "description": "for five"}
    )

    assert response.status_code == 200
    doc = page(response)
    assert doc.named("input", "days")[0].get("value") == "99"
    assert doc.named("input", "people")[0].get("value") == "5"
    assert not doc.has("error-days")


def test_a_line_break_counts_as_one_character(
    logged_in_client: TestClient, fake_describer: FakeDescriber
) -> None:
    link_provider(logged_in_client)
    typed = "a" * 249 + "\r\n" + "b" * 250

    logged_in_client.post("/plans/describe", data={**_DATA, "description": typed})

    assert fake_describer.calls[0].description == "a" * 249 + "\n" + "b" * 250


def test_an_unauthenticated_request_goes_to_login(
    logged_in_client: TestClient, fake_describer: FakeDescriber
) -> None:
    logged_in_client.cookies.clear()

    response = logged_in_client.post(
        "/plans/describe", data={**_DATA, "description": "x"}, follow_redirects=False
    )

    assert (response.status_code, response.headers["location"]) == (303, "/login")
    assert fake_describer.calls == []


def test_make_plan_errors_keep_the_description(logged_in_client: TestClient) -> None:
    link_provider(logged_in_client)

    response = logged_in_client.post(
        "/plans", data={**_DATA, "days": "99", "description": "five dinners"}
    )

    assert response.status_code == 422
    assert page(response).text("plan-description") == "five dinners"


def test_the_describer_needs_a_provider_with_a_model(
    app: FastAPI, logged_in_client: TestClient, fake_describer: FakeDescriber
) -> None:
    with app.state.session_factory() as session:
        assert _providers(app, session).describer() is None
    link_with_model(logged_in_client, "anthropic", None)
    with app.state.session_factory() as session:
        assert _providers(app, session).describer() is None

    link_with_model(logged_in_client, "anthropic", "m2")

    with app.state.session_factory() as session:
        assert _providers(app, session).describer() is fake_describer
    assert (fake_describer.provider, fake_describer.api_key, fake_describer.model) == (
        "anthropic",
        "sk-test-1234",
        "m2",
    )


def test_a_failure_logs_the_provider_model_and_error_class_only(
    app: FastAPI,
    logged_in_client: TestClient,
    fake_describer: FakeDescriber,
    caplog: pytest.LogCaptureFixture,
) -> None:
    link_with_model(logged_in_client, "anthropic", "m2")
    fake_describer.fail = True

    with caplog.at_level(logging.WARNING), app.state.session_factory() as session:
        found = describe_plan(_providers(app, session), "secret words", app.state.clock.today())

    assert found is None
    (record,) = [r for r in caplog.records if r.name == "mealie_manager.services.describe"]
    assert record.getMessage() == (
        "Reading a plan description failed: provider=anthropic model=m2 error=LlmUnavailableError"
    )
    assert record.exc_info is None
