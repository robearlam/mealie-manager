"""Password hashing, key derivation and the same-origin check (ADR-004, ADR-008)."""

import hashlib
import hmac
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

FERNET_INFO = "mealie-manager/fernet"
SESSION_INFO = "mealie-manager/session"

_HASHER = PasswordHasher()
_HASH_LEN = hashlib.sha256().digest_size


def hash_password(password: str) -> str:
    """Return an argon2id hash of the password."""
    return _HASHER.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Check a password against a stored hash; False on mismatch or an invalid hash."""
    try:
        return _HASHER.verify(password_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def derive_key(secret_key: str, info: str, length: int = 32) -> bytes:
    """Derive a key with HKDF-SHA256 (RFC 5869), using an all-zero salt."""
    prk = hmac.new(bytes(_HASH_LEN), secret_key.encode(), hashlib.sha256).digest()
    okm = b""
    block = b""
    counter = 1
    while len(okm) < length:
        block = hmac.new(prk, block + info.encode() + bytes([counter]), hashlib.sha256).digest()
        okm += block
        counter += 1
    return okm[:length]


def session_secret(secret_key: str) -> str:
    """Return the signing secret for the session cookie."""
    return derive_key(secret_key, SESSION_INFO).hex()


def _host_of(url: str) -> str | None:
    try:
        return urlsplit(url).netloc or None
    except ValueError:
        return None


def origin_allowed(origin: str | None, referer: str | None, host: str | None) -> bool:
    """Same-origin check for state-changing requests; absent headers are allowed."""
    source = origin if origin is not None else referer
    if source is None:
        return True
    return host is not None and _host_of(source) == host
