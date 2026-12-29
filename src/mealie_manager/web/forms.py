"""Form input models. Messages are raised verbatim so tests can assert the exact text."""

import datetime as dt
from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ValidationError, field_validator, model_validator
from pydantic_core import PydanticCustomError

from mealie_manager.domain.levels import Preference
from mealie_manager.domain.models import MEAL_ORDER, LeftoverMode, Meal, PlanRequest
from mealie_manager.messages import (
    CHOOSE_AT_LEAST_ONE_MEAL,
    CHOOSE_LEFTOVERS,
    DAYS_RANGE,
    ENTER_MEALIE_URL,
    INVALID_DATE,
    NEXT_DAY_LUNCH_NEEDS_LUNCH,
    NO_REPEAT_RANGE,
    PASSWORD_REQUIRED,
    PASSWORDS_DONT_MATCH,
    PEOPLE_RANGE,
    SUGGESTION_COUNT_RANGE,
    URL_MUST_BE_HTTP,
)


class SetupForm(BaseModel):
    password: str = ""
    password_confirm: str = ""

    @model_validator(mode="after")
    def _check(self) -> "SetupForm":
        if not self.password:
            raise PydanticCustomError("password_required", PASSWORD_REQUIRED)
        if self.password != self.password_confirm:
            raise PydanticCustomError("password_mismatch", PASSWORDS_DONT_MATCH)
        return self


class LoginForm(BaseModel):
    password: str = ""


class MealieForm(BaseModel):
    """Mealie connection fields. A blank key is allowed: the service may use the stored one."""

    base_url: str = ""
    api_key: str = ""

    @field_validator("base_url")
    @classmethod
    def _normalise_url(cls, value: str) -> str:
        url = value.strip()
        if not url:
            raise PydanticCustomError("mealie_url_required", ENTER_MEALIE_URL)
        if not url.lower().startswith(("http://", "https://")):
            raise PydanticCustomError("mealie_url_scheme", URL_MUST_BE_HTTP)
        return url.rstrip("/")

    @field_validator("api_key")
    @classmethod
    def _strip_key(cls, value: str) -> str:
        return value.strip()


DAYS_RANGE_BOUNDS = (1, 14)
PEOPLE_RANGE_BOUNDS = (1, 12)
MAX_SEED = 2**63


def parse_ascii_int(value: object) -> int | None:
    """An integer from ASCII digits only (surrounding whitespace allowed), else None.

    ``int()`` alone also takes ``+5``, ``-5``, ``1_000`` and non-ASCII digits such as ``٣``.
    """
    text = str(value).strip()
    if not (text.isascii() and text.isdigit()):
        return None
    return int(text)


def _bounded_int(value: object, bounds: tuple[int, int], error: PydanticCustomError) -> int:
    number = parse_ascii_int(value)
    if number is None:
        raise error
    if not bounds[0] <= number <= bounds[1]:
        raise error
    return number


class PlanForm(BaseModel):
    """The plan form (F03). Build it from the raw strings of the request."""

    start: dt.date
    days: int
    people: int
    meals: tuple[Meal, ...]
    leftovers: LeftoverMode
    seed: int | None = None
    preferences: tuple[Preference, ...] = ()
    reuse_existing: bool = False

    @field_validator("reuse_existing", mode="before")
    @classmethod
    def _check_reuse_existing(cls, value: object) -> bool:
        return value == "on"

    @field_validator("preferences", mode="before")
    @classmethod
    def _check_preferences(cls, value: object) -> tuple[Preference, ...]:
        raw = value if isinstance(value, (list, tuple)) else [value]
        return tuple(preference for preference in Preference if preference in raw)

    @field_validator("start", mode="before")
    @classmethod
    def _parse_start(cls, value: object) -> dt.date:
        try:
            return dt.date.fromisoformat(str(value).strip())
        except ValueError:
            raise PydanticCustomError("start_invalid", INVALID_DATE) from None

    @field_validator("days", mode="before")
    @classmethod
    def _check_days(cls, value: object) -> int:
        return _bounded_int(value, DAYS_RANGE_BOUNDS, PydanticCustomError("days_range", DAYS_RANGE))

    @field_validator("people", mode="before")
    @classmethod
    def _check_people(cls, value: object) -> int:
        error = PydanticCustomError("people_range", PEOPLE_RANGE)
        return _bounded_int(value, PEOPLE_RANGE_BOUNDS, error)

    @field_validator("meals", mode="before")
    @classmethod
    def _check_meals(cls, value: object) -> tuple[Meal, ...]:
        raw = value if isinstance(value, (list, tuple)) else [value]
        chosen = {Meal(str(item)) for item in raw if item in set(Meal)}
        meals = tuple(meal for meal in MEAL_ORDER if meal in chosen)
        if not meals:
            raise PydanticCustomError("meals_required", CHOOSE_AT_LEAST_ONE_MEAL)
        return meals

    @field_validator("leftovers", mode="before")
    @classmethod
    def _check_leftovers(cls, value: object) -> LeftoverMode:
        try:
            return LeftoverMode(str(value).strip())
        except ValueError:
            raise PydanticCustomError("leftovers_invalid", CHOOSE_LEFTOVERS) from None

    @field_validator("seed", mode="before")
    @classmethod
    def _parse_seed(cls, value: object) -> int | None:
        number = parse_ascii_int(value)
        return number if number is not None and number < MAX_SEED else None

    @model_validator(mode="after")
    def _check_leftover_meal(self) -> "PlanForm":
        if self.leftovers is LeftoverMode.NEXT_DAY_LUNCH and Meal.LUNCH not in self.meals:
            raise PydanticCustomError("leftovers_needs_lunch", NEXT_DAY_LUNCH_NEEDS_LUNCH)
        return self

    def to_request(self) -> PlanRequest:
        return PlanRequest(
            self.start,
            self.days,
            self.people,
            self.meals,
            self.leftovers,
            self.seed,
            self.preferences,
            self.reuse_existing,
        )


def _described_value(key: str, value: object) -> str | int | None:
    """The form value for a described ``start``, ``days``, ``people`` or ``leftovers``, or None
    when it fails the form's limits."""
    try:
        if key == "start":
            return dt.date.fromisoformat(str(value).strip()).isoformat()
        if key == "leftovers":
            return LeftoverMode(str(value).strip()).value
        bounds = DAYS_RANGE_BOUNDS if key == "days" else PEOPLE_RANGE_BOUNDS
        number = parse_ascii_int(value)  # raises for a string of thousands of digits
    except ValueError:
        return None
    return number if number is not None and bounds[0] <= number <= bounds[1] else None


def _apply_meals(form: dict[str, Any], value: object) -> bool:
    """Put the known meals of ``value`` in ``form``; True when something was left out."""
    raw = value if isinstance(value, (list, tuple)) else [value]
    known = [meal.value for meal in MEAL_ORDER if meal.value in raw]
    if not known:
        return True
    form["meals"] = known
    return any(item not in list(Meal) for item in raw)


def _apply_preferences(form: dict[str, Any], settings: Mapping[str, object]) -> bool:
    """Tick or untick the described preferences; True when one was not a yes or no."""
    ticked = set(form["preferences"])
    left_out = False
    for preference in Preference:
        if preference.value not in settings:
            continue
        value = settings[preference.value]
        if value is True:
            ticked.add(preference.value)
        elif value is False:
            ticked.discard(preference.value)
        else:
            left_out = True
    form["preferences"] = [preference.value for preference in Preference if preference in ticked]
    return left_out


def apply_description(
    current: Mapping[str, Any], settings: Mapping[str, object]
) -> tuple[dict[str, Any], bool]:
    """Put a description's settings into the form values, within the form's limits (F81).

    Returns the new values and whether anything was left out; a failing value keeps the current
    one.
    """
    form = dict(current)
    left_out = False
    for key in ("start", "days", "people", "leftovers"):
        if key in settings:
            passing = _described_value(key, settings[key])
            if passing is None:
                left_out = True
            else:
                form[key] = passing
    if "meals" in settings:
        left_out = _apply_meals(form, settings["meals"]) or left_out
    left_out = _apply_preferences(form, settings) or left_out
    if form["leftovers"] == LeftoverMode.NEXT_DAY_LUNCH and Meal.LUNCH not in form["meals"]:
        form["leftovers"] = LeftoverMode.NONE.value
        # Only a contradiction within the AI's own answer counts as left out. (Meals that
        # failed the limits have set ``left_out`` already.)
        asked = str(settings.get("leftovers")).strip() == LeftoverMode.NEXT_DAY_LUNCH
        left_out = left_out or ("meals" in settings and asked)
    return form, left_out


NO_REPEAT_BOUNDS = (0, 365)
SUGGESTION_COUNT_BOUNDS = (0, 10)


class PlanningForm(BaseModel):
    """The planning settings form (F12). ``staples`` is the raw text, one per line."""

    no_repeat_days: int
    suggestion_count: int
    staples: str = ""

    @field_validator("no_repeat_days", mode="before")
    @classmethod
    def _check_no_repeat(cls, value: object) -> int:
        error = PydanticCustomError("no_repeat_range", NO_REPEAT_RANGE)
        return _bounded_int(value, NO_REPEAT_BOUNDS, error)

    @field_validator("suggestion_count", mode="before")
    @classmethod
    def _check_suggestion_count(cls, value: object) -> int:
        error = PydanticCustomError("suggestion_count_range", SUGGESTION_COUNT_RANGE)
        return _bounded_int(value, SUGGESTION_COUNT_BOUNDS, error)


_FIELD_ERRORS = {
    "no_repeat_range": ("no_repeat_days", NO_REPEAT_RANGE),
    "suggestion_count_range": ("suggestion_count", SUGGESTION_COUNT_RANGE),
    "start_invalid": ("start", INVALID_DATE),
    "days_range": ("days", DAYS_RANGE),
    "people_range": ("people", PEOPLE_RANGE),
    "meals_required": ("meals", CHOOSE_AT_LEAST_ONE_MEAL),
    "leftovers_invalid": ("leftovers", CHOOSE_LEFTOVERS),
    "leftovers_needs_lunch": ("leftovers", NEXT_DAY_LUNCH_NEEDS_LUNCH),
    "password_required": ("password", PASSWORD_REQUIRED),
    "password_mismatch": ("password_confirm", PASSWORDS_DONT_MATCH),
    "mealie_url_required": ("base_url", ENTER_MEALIE_URL),
    "mealie_url_scheme": ("base_url", URL_MUST_BE_HTTP),
}


def field_errors(error: ValidationError) -> dict[str, str]:
    """Map a form validation error to the field it belongs to."""
    messages: dict[str, str] = {}
    for item in error.errors():
        mapped = _FIELD_ERRORS.get(item["type"])
        if mapped is not None:
            messages[mapped[0]] = mapped[1]
    return messages
