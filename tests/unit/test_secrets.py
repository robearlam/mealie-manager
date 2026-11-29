import pytest

from mealie_manager.security import SecretUnreadableError, decrypt, encrypt, mask

SECRET = "unit-secret-key-0123456789-abcdefghijklmnop"


def test_round_trip() -> None:
    token = encrypt(SECRET, "api-key-1234")
    assert decrypt(SECRET, token) == "api-key-1234"


def test_token_hides_plaintext_and_is_salted() -> None:
    first = encrypt(SECRET, "api-key-1234")
    assert "api-key-1234" not in first
    assert first != encrypt(SECRET, "api-key-1234")


def test_other_secret_cannot_decrypt() -> None:
    token = encrypt(SECRET, "api-key-1234")
    with pytest.raises(SecretUnreadableError):
        decrypt(SECRET + "-changed", token)


@pytest.mark.parametrize("token", ["", "not-a-token", "gAAAAA"])
def test_corrupt_token_is_unreadable(token: str) -> None:
    with pytest.raises(SecretUnreadableError):
        decrypt(SECRET, token)


def test_mask_shows_last_four() -> None:
    assert mask("abcdef1234") == "••••1234"
    assert mask("12345") == "••••2345"


@pytest.mark.parametrize("value", ["", "a", "abcd"])
def test_mask_of_short_secret_shows_bullets_only(value: str) -> None:
    assert mask(value) == "••••"
