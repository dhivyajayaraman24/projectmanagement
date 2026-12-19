"""Password hashing helpers for preview-only local access."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

ALGORITHM = "pbkdf2_sha256"
ITERATIONS = 390_000
SALT_BYTES = 16
KEY_BYTES = 32


class PasswordHashError(Exception):
    """Raised when a stored password hash cannot be verified safely."""


def hash_password(password: str) -> str:
    """Hash a plaintext password with PBKDF2-HMAC-SHA256."""
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=KEY_BYTES,
    )
    return (
        f"{ALGORITHM}${ITERATIONS}$"
        f"{_encode(salt)}${_encode(digest)}"
    )


def verify_password(password: str, encoded_hash: str) -> bool:
    """Verify a plaintext password against a stored encoded hash."""
    try:
        algorithm, iterations_raw, salt_raw, digest_raw = encoded_hash.split(
            "$",
            3,
        )
        if algorithm != ALGORITHM:
            raise PasswordHashError("unsupported password hash")
        iterations = int(iterations_raw)
        salt = _decode(salt_raw)
        expected = _decode(digest_raw)
    except (ValueError, TypeError) as exc:
        raise PasswordHashError("invalid password hash") from exc

    actual = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        iterations,
        dklen=len(expected),
    )
    return hmac.compare_digest(actual, expected)


def _encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _decode(value: str) -> bytes:
    padding = "=" * (-len(value) % 4)
    return base64.urlsafe_b64decode(f"{value}{padding}")


__all__ = [
    "PasswordHashError",
    "hash_password",
    "verify_password",
]
