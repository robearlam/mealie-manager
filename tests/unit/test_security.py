from mealie_manager.security import (
    FERNET_INFO,
    SESSION_INFO,
    derive_key,
    hash_password,
    origin_allowed,
    session_secret,
    verify_password,
)


def test_hash_is_argon2id_and_hides_password() -> None:
    hashed = hash_password("hunter2 with spaces")
    assert hashed.startswith("$argon2id$")
    assert "hunter2" not in hashed


def test_hashes_are_salted() -> None:
    assert hash_password("same") != hash_password("same")


def test_verify_right_and_wrong_password() -> None:
    hashed = hash_password("right")
    assert verify_password(hashed, "right") is True
    assert verify_password(hashed, "wrong") is False


def test_verify_malformed_hash_is_false() -> None:
    assert verify_password("not a hash", "anything") is False


def test_derive_key_matches_rfc5869_case_3() -> None:
    okm = derive_key("\x0b" * 22, "", 42)
    assert okm.hex() == (
        "8da4e775a563c18f715f802a063c5a31b8a11f5c5ee1879ec3454e5f3c738d2d9d201395faa4b61a96c8"
    )


def test_derive_key_is_deterministic_and_separated_by_info() -> None:
    assert derive_key("k", SESSION_INFO) == derive_key("k", SESSION_INFO)
    assert derive_key("k", SESSION_INFO) != derive_key("k", FERNET_INFO)
    assert len(derive_key("k", SESSION_INFO)) == 32
    assert session_secret("k") == derive_key("k", SESSION_INFO).hex()


def test_origin_matching() -> None:
    assert origin_allowed("http://app.test", None, "app.test") is True


def test_origin_mismatch() -> None:
    assert origin_allowed("http://evil.example", None, "app.test") is False


def test_origin_null() -> None:
    assert origin_allowed("null", None, "app.test") is False


def test_referer_fallback() -> None:
    assert origin_allowed(None, "http://app.test/login", "app.test") is True
    assert origin_allowed(None, "http://evil.example/x", "app.test") is False


def test_both_absent_allowed() -> None:
    assert origin_allowed(None, None, "app.test") is True


def test_host_with_port() -> None:
    assert origin_allowed("http://app.test:8080", None, "app.test:8080") is True
    assert origin_allowed("http://app.test:9999", None, "app.test:8080") is False
