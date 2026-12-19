"""Server-side authentication attempts and application sessions."""

from __future__ import annotations

import base64
import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

IDLE_LIMIT = timedelta(minutes=30)
ABSOLUTE_LIMIT = timedelta(hours=8)
ATTEMPT_LIMIT = timedelta(minutes=10)


@dataclass(frozen=True)
class AuthAttempt:
    """One-time authorization-code flow correlation record."""

    state: str
    nonce: str
    code_verifier: str
    created_at: datetime
    expires_at: datetime


@dataclass
class SessionRecord:
    """Authenticated application session stored outside the browser."""

    session_id: str
    issuer: str
    subject: str
    display_name: str | None
    csrf_proof: str
    token_material: dict[str, str]
    created_at: datetime
    last_seen_at: datetime
    expires_at: datetime


def utc_now() -> datetime:
    """Return the current UTC time with timezone information."""
    return datetime.now(UTC)


def generate_pkce_verifier() -> str:
    """Create a high-entropy PKCE verifier."""
    return secrets.token_urlsafe(64)


def pkce_challenge(verifier: str) -> str:
    """Return the S256 code challenge for a PKCE verifier."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()


class SessionStore:
    """In-memory attempt and session store for the preview service."""

    def __init__(self) -> None:
        self._attempts: dict[str, AuthAttempt] = {}
        self._sessions: dict[str, SessionRecord] = {}

    def create_attempt(self) -> AuthAttempt:
        """Create a fresh one-time login attempt."""
        now = utc_now()
        state = secrets.token_urlsafe(32)
        attempt = AuthAttempt(
            state=state,
            nonce=secrets.token_urlsafe(32),
            code_verifier=generate_pkce_verifier(),
            created_at=now,
            expires_at=now + ATTEMPT_LIMIT,
        )
        self._attempts[state] = attempt
        return attempt

    def consume_attempt(self, state: str | None) -> AuthAttempt | None:
        """Consume a login attempt exactly once if it is still valid."""
        if not state:
            return None
        attempt = self._attempts.pop(state, None)
        if attempt is None:
            return None
        if attempt.expires_at <= utc_now():
            return None
        return attempt

    def create_session(
        self,
        *,
        issuer: str,
        subject: str,
        display_name: str | None,
        token_material: dict[str, str],
    ) -> SessionRecord:
        """Create an opaque application session bound to issuer and subject."""
        now = utc_now()
        session = SessionRecord(
            session_id=secrets.token_urlsafe(48),
            issuer=issuer,
            subject=subject,
            display_name=display_name,
            csrf_proof=secrets.token_urlsafe(32),
            token_material=token_material,
            created_at=now,
            last_seen_at=now,
            expires_at=now + ABSOLUTE_LIMIT,
        )
        self._sessions[session.session_id] = session
        return session

    def get_session(self, session_id: str | None) -> SessionRecord | None:
        """Return a live session and refresh its idle deadline."""
        if not session_id:
            return None
        session = self._sessions.get(session_id)
        if session is None:
            return None
        now = utc_now()
        idle_expired = session.last_seen_at + IDLE_LIMIT <= now
        absolute_expired = session.expires_at <= now
        if idle_expired or absolute_expired:
            self.invalidate_session(session_id)
            return None
        session.last_seen_at = now
        return session

    def invalidate_session(self, session_id: str | None) -> None:
        """Remove a session and its server-side token material."""
        if session_id:
            self._sessions.pop(session_id, None)


__all__ = [
    "ABSOLUTE_LIMIT",
    "ATTEMPT_LIMIT",
    "IDLE_LIMIT",
    "AuthAttempt",
    "SessionRecord",
    "SessionStore",
    "pkce_challenge",
]
