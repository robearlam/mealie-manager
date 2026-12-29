from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from mealie_manager.domain.models import LeftoverMode, Meal
from mealie_manager.web.forms import (
    MealieForm,
    PlanForm,
    PlanningForm,
    SetupForm,
    apply_description,
    field_errors,
)

_CURRENT: dict[str, Any] = {
    "start": "2027-01-05",
    "days": "4",
    "people": "3",
    "meals": ["dinner"],
    "leftovers": "none",
    "preferences": ["lower_cost"],
    "seed": "",
    "reuse_existing": True,
}


@pytest.mark.parametrize(
    ("key", "value", "applied"),
    [
        ("start", " 2026-12-28 ", "2026-12-28"),
        ("days", 1, 1),
        ("days", "14", 14),
        ("people", 1, 1),
        ("people", 12, 12),
        ("leftovers", "same_meal", "same_meal"),
    ],
)
def test_a_described_value_within_the_limits_is_applied(
    key: str, value: object, applied: object
) -> None:
    assert apply_description(_CURRENT, {key: value}) == ({**_CURRENT, key: applied}, False)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("start", "next week"),
        ("start", "2026-13-01"),
        ("days", 0),
        ("days", 15),
        ("days", True),
        ("days", 2.5),
        ("days", "9" * 5000),
        ("people", 0),
        ("people", 13),
        ("meals", []),
        ("meals", ["brunch"]),
        ("meals", [{}]),
        ("leftovers", "freeze them"),
        ("lower_calorie", "yes"),
        ("higher_protein", 1),
    ],
)
def test_a_described_value_outside_the_limits_is_left_out(key: str, value: object) -> None:
    assert apply_description(_CURRENT, {key: value}) == (_CURRENT, True)


@pytest.mark.parametrize(
    ("value", "meals", "left_out"),
    [
        ("lunch", ["lunch"], False),
        (["dinner", "breakfast", "dinner"], ["breakfast", "dinner"], False),
        (["lunch", "brunch"], ["lunch"], True),
        (["lunch", {}], ["lunch"], True),
    ],
)
def test_described_meals(value: object, meals: list[str], left_out: bool) -> None:
    assert apply_description(_CURRENT, {"meals": value}) == (
        {**_CURRENT, "meals": meals},
        left_out,
    )


def test_described_preferences_tick_and_untick_in_form_order() -> None:
    settings = {"higher_protein": True, "lower_calorie": True, "lower_cost": False}

    form, left_out = apply_description(_CURRENT, settings)

    assert form["preferences"] == ["lower_calorie", "higher_protein"]
    assert left_out is False


@pytest.mark.parametrize(
    ("settings", "left_out"),
    [
        ({"meals": ["dinner"], "leftovers": "next_day_lunch"}, True),
        ({"leftovers": "next_day_lunch"}, False),
        ({"meals": ["dinner"]}, False),
    ],
)
def test_next_day_lunch_without_lunch_becomes_none(
    settings: dict[str, object], left_out: bool
) -> None:
    current = {**_CURRENT, "leftovers": "next_day_lunch"}

    form, got = apply_description(current, settings)

    assert (form["leftovers"], got) == ("none", left_out)


def test_apply_description_does_not_change_its_input() -> None:
    before = {**_CURRENT, "preferences": ["lower_cost"]}

    apply_description(before, {"days": 2, "lower_cost": False})

    assert before == _CURRENT


def test_empty_password_is_rejected() -> None:
    with pytest.raises(ValidationError) as info:
        SetupForm(password="", password_confirm="")
    assert field_errors(info.value) == {"password": "Enter a password"}


def test_mismatch_is_reported_on_confirm() -> None:
    with pytest.raises(ValidationError) as info:
        SetupForm(password="abc", password_confirm="abd")
    assert field_errors(info.value) == {"password_confirm": "Passwords don't match"}


def test_valid_pair_passes() -> None:
    assert SetupForm(password="abc", password_confirm="abc").password == "abc"


def test_mealie_form_normalises_url_and_strips_key() -> None:
    form = MealieForm(base_url="  https://Mealie.example.com/sub//  ", api_key="  k  ")
    assert (form.base_url, form.api_key) == ("https://Mealie.example.com/sub", "k")


def test_mealie_form_blank_key_is_allowed() -> None:
    assert MealieForm(base_url="http://x", api_key="").api_key == ""


@pytest.mark.parametrize(
    ("url", "message"),
    [
        ("", "Enter the Mealie URL"),
        ("   ", "Enter the Mealie URL"),
        ("ftp://x", "Enter a URL starting with http:// or https://"),
        ("mealie.local", "Enter a URL starting with http:// or https://"),
    ],
)
def test_mealie_form_url_errors(url: str, message: str) -> None:
    with pytest.raises(ValidationError) as info:
        MealieForm(base_url=url, api_key="k")
    assert field_errors(info.value) == {"base_url": message}


def _plan(**overrides: object) -> PlanForm:
    values: dict[str, object] = {
        "start": "2026-12-01",
        "days": "7",
        "people": "2",
        "meals": ["dinner"],
        "leftovers": "none",
        "seed": "",
    }
    values.update(overrides)
    return PlanForm(**values)


def _plan_errors(**overrides: object) -> dict[str, str]:
    with pytest.raises(ValidationError) as info:
        _plan(**overrides)
    return field_errors(info.value)


def test_plan_form_valid_request() -> None:
    request = _plan(meals=["dinner", "breakfast", "dinner", "brunch"], seed="42").to_request()
    assert request.start == date(2026, 12, 1)
    assert (request.days, request.people, request.seed) == (7, 2, 42)
    assert request.meals == (Meal.BREAKFAST, Meal.DINNER)
    assert request.leftovers is LeftoverMode.NONE


@pytest.mark.parametrize("days", ["1", "14", " 5 "])
def test_plan_form_days_accepted(days: str) -> None:
    assert _plan(days=days).days == int(days)


@pytest.mark.parametrize("days", ["0", "15", "abc", "", "-1", "1.5"])
def test_plan_form_days_refused(days: str) -> None:
    assert _plan_errors(days=days) == {"days": "Must be between 1 and 14"}


@pytest.mark.parametrize("people", ["1", "12"])
def test_plan_form_people_accepted(people: str) -> None:
    assert _plan(people=people).people == int(people)


@pytest.mark.parametrize("people", ["0", "13", "abc", ""])
def test_plan_form_people_refused(people: str) -> None:
    assert _plan_errors(people=people) == {"people": "Must be between 1 and 12"}


@pytest.mark.parametrize("meals", [[], ["brunch"], ["", "x"]])
def test_plan_form_needs_a_known_meal(meals: list[str]) -> None:
    assert _plan_errors(meals=meals) == {"meals": "Choose at least one meal"}


@pytest.mark.parametrize("start", ["", "tomorrow", "2026-13-01", "2026-02-30"])
def test_plan_form_bad_start(start: str) -> None:
    assert _plan_errors(start=start) == {"start": "Enter a valid date"}


def test_plan_form_next_day_lunch_needs_lunch() -> None:
    assert _plan_errors(leftovers="next_day_lunch") == {
        "leftovers": "Next day's lunch needs lunch selected"
    }
    assert _plan(leftovers="next_day_lunch", meals=["lunch"]).leftovers is (
        LeftoverMode.NEXT_DAY_LUNCH
    )


def test_plan_form_unknown_leftovers_refused() -> None:
    assert _plan_errors(leftovers="sometimes") == {"leftovers": "Choose where leftovers go"}


@pytest.mark.parametrize(
    ("seed", "expected"),
    [("", None), ("0", 0), ("42", 42), (" 7 ", 7), ("junk", None), ("-3", None), ("1e3", None)],
)
def test_plan_form_seed(seed: str, expected: int | None) -> None:
    assert _plan(seed=seed).seed == expected


def test_plan_form_reports_every_field_error() -> None:
    errors = _plan_errors(start="x", days="0", people="0", meals=[])
    assert set(errors) == {"start", "days", "people", "meals"}


@pytest.mark.parametrize(("value", "expected"), [("on", True), ("", False), ("true", False)])
def test_plan_form_reuse_existing_is_ticked_only_by_on(value: str, expected: bool) -> None:
    assert _plan(reuse_existing=value).to_request().reuse_existing is expected


def test_plan_form_reuse_existing_is_off_when_missing() -> None:
    assert _plan().to_request().reuse_existing is False


def _planning_errors(**overrides: str) -> dict[str, str]:
    data = {"no_repeat_days": "14", "suggestion_count": "3", "staples": ""} | overrides
    with pytest.raises(ValidationError) as info:
        PlanningForm(**data)
    return field_errors(info.value)


@pytest.mark.parametrize("days", ["0", "1", "7", "14", "365", " 30 "])
def test_planning_form_no_repeat_days_accepted(days: str) -> None:
    form = PlanningForm(no_repeat_days=days, suggestion_count="3", staples="")
    assert form.no_repeat_days == int(days)


@pytest.mark.parametrize("days", ["366", "400", "-1", "abc", "", "1.5"])
def test_planning_form_no_repeat_days_refused(days: str) -> None:
    assert _planning_errors(no_repeat_days=days) == {"no_repeat_days": "Must be between 0 and 365"}


@pytest.mark.parametrize("count", ["0", "3", "10"])
def test_planning_form_suggestion_count_accepted(count: str) -> None:
    form = PlanningForm(no_repeat_days="14", suggestion_count=count, staples="")
    assert form.suggestion_count == int(count)


@pytest.mark.parametrize("count", ["11", "-1", "x", ""])
def test_planning_form_suggestion_count_refused(count: str) -> None:
    assert _planning_errors(suggestion_count=count) == {
        "suggestion_count": "Must be between 0 and 10"
    }


ARABIC_THREE = chr(0x0663)
FULLWIDTH_FIVE = chr(0xFF15)
NOT_ASCII_DIGITS = ["+5", "-5", "5 5", ARABIC_THREE, FULLWIDTH_FIVE, "1_000"]


@pytest.mark.parametrize("value", NOT_ASCII_DIGITS)
def test_integer_fields_refuse_anything_but_ascii_digits(value: str) -> None:
    assert _plan_errors(days=value) == {"days": "Must be between 1 and 14"}
    assert _plan_errors(people=value) == {"people": "Must be between 1 and 12"}
    assert _planning_errors(no_repeat_days=value) == {"no_repeat_days": "Must be between 0 and 365"}
    assert _planning_errors(suggestion_count=value) == {
        "suggestion_count": "Must be between 0 and 10"
    }


@pytest.mark.parametrize("value", ["7", " 7 "])
def test_integer_fields_accept_surrounding_whitespace(value: str) -> None:
    form = _plan(days=value, people=value)
    assert (form.days, form.people) == (7, 7)
    planning = PlanningForm(no_repeat_days=value, suggestion_count=value, staples="")
    assert (planning.no_repeat_days, planning.suggestion_count) == (7, 7)


@pytest.mark.parametrize("seed", ["+5", ARABIC_THREE, FULLWIDTH_FIVE, "1_000"])
def test_plan_form_seed_ignores_non_ascii_digit_input(seed: str) -> None:
    assert _plan(seed=seed).seed is None


def test_spaces_are_kept() -> None:
    form = SetupForm(password="  a b  ", password_confirm="  a b  ")
    assert form.password == "  a b  "
