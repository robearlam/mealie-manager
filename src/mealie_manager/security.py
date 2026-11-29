"""Password hashing, key derivation and the same-origin check (ADR-004, ADR-008)."""

import base64
import hashlib
import hmac
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken

MASK_BULLETS = "••••"
MASK_VISIBLE = 4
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


class SecretUnreadableError(Exception):
    """A stored secret cannot be decrypted (the secret key changed or the token is corrupt)."""


def _fernet(secret_key: str) -> Fernet:
    return Fernet(base64.urlsafe_b64encode(derive_key(secret_key, FERNET_INFO)))


def encrypt(secret_key: str, plaintext: str) -> str:
    """Encrypt a secret for storage with a key derived from the secret key (ADR-004)."""
    return _fernet(secret_key).encrypt(plaintext.encode()).decode()


def decrypt(secret_key: str, token: str) -> str:
    """Decrypt a stored token; raise SecretUnreadableError when it cannot be read."""
    try:
        return _fernet(secret_key).decrypt(token.encode()).decode()
    except (InvalidToken, ValueError) as exc:
        raise SecretUnreadableError from exc


def mask(plaintext: str) -> str:
    """Show a secret as bullets plus its last 4 characters; short secrets show bullets only."""
    if len(plaintext) <= MASK_VISIBLE:
        return MASK_BULLETS
    return MASK_BULLETS + plaintext[-MASK_VISIBLE:]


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
