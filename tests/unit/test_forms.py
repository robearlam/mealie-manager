import pytest
from pydantic import ValidationError

from mealie_manager.web.forms import SetupForm, field_errors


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


def test_spaces_are_kept() -> None:
    form = SetupForm(password="  a b  ", password_confirm="  a b  ")
    assert form.password == "  a b  "
