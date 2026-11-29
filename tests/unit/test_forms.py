import pytest
from pydantic import ValidationError

from mealie_manager.web.forms import MealieForm, SetupForm, field_errors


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


def test_spaces_are_kept() -> None:
    form = SetupForm(password="  a b  ", password_confirm="  a b  ")
    assert form.password == "  a b  "
