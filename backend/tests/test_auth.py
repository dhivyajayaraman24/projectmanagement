"""Tests for managed identity and session-aware entry."""

import json
from datetime import UTC, datetime, timedelta
from unittest import TestCase
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient

from api import auth as auth_module
from api.auth import SESSION_COOKIE
from api.identity_provider import ProviderIdentity, callback_failure_outcome
from api.main import app
from api.session_store import AuthAttempt, SessionStore


class FakeIdentityProvider:
    """Deterministic identity provider used by auth route tests."""

    def __init__(self) -> None:
        self.authorization_calls = 0
        self.session_store = SessionStore()

    def authorization_url(self, attempt: AuthAttempt) -> str:
        self.authorization_calls += 1
        return (
            "https://provider.example/authorize"
            f"?state={attempt.state}&nonce={attempt.nonce}"
        )

    async def exchange_callback(
        self,
        *,
        code: str,
        attempt: AuthAttempt,
    ) -> ProviderIdentity:
        return ProviderIdentity(
            issuer="https://provider.example",
            subject="immutable-subject",
            display_name="Invited Staff",
            token_material={
                "access_token": f"access-{code}",
                "id_token": f"id-token-{attempt.nonce}",
            },
        )


@pytest.fixture(name="fake_provider")
def fake_provider_fixture() -> FakeIdentityProvider:
    """Override auth dependencies for each route test."""
    provider = FakeIdentityProvider()
    app.dependency_overrides[auth_module.get_session_store] = (
        lambda: provider.session_store
    )
    app.dependency_overrides[auth_module.get_identity_provider] = (
        lambda: provider
    )
    yield provider
    app.dependency_overrides.pop(auth_module.get_session_store, None)
    app.dependency_overrides.pop(auth_module.get_identity_provider, None)


# feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-001 ac_id=AC-001 verifies an invited callback creates a session.
@pytest.mark.asyncio
async def test_successful_invited_callback_opens_dashboard(
    fake_provider: FakeIdentityProvider,
) -> None:
    """Successful invited callbacks establish app sessions."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        login_response = await client.get("/auth/login")
        login_state = parse_qs(
            urlparse(login_response.headers["location"]).query,
        )["state"][0]

        callback_response = await client.get(
            f"/auth/callback?code=invited-code&state={login_state}",
        )
        session_response = await client.get("/api/session")

    session_body = session_response.json()
    checks.assertEqual(fake_provider.authorization_calls, 1)
    checks.assertEqual(callback_response.status_code, 302)
    checks.assertEqual(callback_response.headers["location"], "/dashboard")
    checks.assertNotIn("access-invited-code", callback_response.text)
    checks.assertIs(session_body["authenticated"], True)
    checks.assertEqual(session_body["display_name"], "Invited Staff")
    checks.assertTrue(session_body["csrf_proof"])


# feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-001 ac_id=AC-001 verifies provider cancellation is sanitized.
@pytest.mark.asyncio
async def test_provider_cancellation_returns_welcome_without_retry(
    fake_provider: FakeIdentityProvider,
) -> None:
    """Provider cancellation does not create a new sign-in attempt."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        login_response = await client.get("/auth/login")
        login_state = parse_qs(
            urlparse(login_response.headers["location"]).query,
        )["state"][0]

        callback_response = await client.get(
            "/auth/callback"
            f"?error=access_denied&error_description=raw&state={login_state}",
        )
        session_response = await client.get("/api/session?signin=cancelled")

    checks.assertEqual(fake_provider.authorization_calls, 1)
    checks.assertEqual(callback_response.status_code, 302)
    checks.assertEqual(
        callback_response.headers["location"],
        "/?signin=cancelled",
    )
    checks.assertNotIn("raw", callback_response.headers["location"])
    checks.assertIsNone(
        fake_provider.session_store.consume_attempt(login_state),
    )
    checks.assertEqual(
        session_response.json(),
        {
            "authenticated": False,
            "sign_in_outcome": "cancelled",
            "preview_available": True,
        },
    )


# feature_id=REQ-008 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-001 ac_id=AC-002 verifies entry URLs do not launch OIDC.
@pytest.mark.asyncio
async def test_signed_out_entry_urls_render_shell_without_login(
    fake_provider: FakeIdentityProvider,
) -> None:
    """Signed-out entry routes render the app shell only."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        welcome_response = await client.get("/")
        dashboard_response = await client.get("/dashboard")

    checks.assertEqual(welcome_response.status_code, 200)
    checks.assertEqual(dashboard_response.status_code, 200)
    checks.assertIn("To-Do List Tracker", welcome_response.text)
    checks.assertIn("To-Do List Tracker", dashboard_response.text)
    checks.assertEqual(fake_provider.authorization_calls, 0)


# feature_id=REQ-008 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-001 ac_id=AC-002 verifies logout clears session and returns welcome.
@pytest.mark.asyncio
async def test_logout_invalidates_session_and_returns_welcome(
    fake_provider: FakeIdentityProvider,
) -> None:
    """Logout is same-origin, CSRF-bound and redirects to welcome."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        login_response = await client.get("/auth/login")
        login_state = parse_qs(
            urlparse(login_response.headers["location"]).query,
        )["state"][0]
        await client.get(f"/auth/callback?code=invited-code&state={login_state}")

        session_response = await client.get("/api/session")
        logout_response = await client.post(
            "/auth/logout",
            headers={
                "origin": "https://testserver",
                "x-csrf-proof": session_response.json()["csrf_proof"],
            },
        )
        signed_out_response = await client.get("/api/session")

    checks.assertEqual(fake_provider.authorization_calls, 1)
    checks.assertEqual(logout_response.status_code, 303)
    checks.assertEqual(logout_response.headers["location"], "/")
    checks.assertEqual(
        signed_out_response.json(),
        {
            "authenticated": False,
            "preview_available": True,
        },
    )


# feature_id=REQ-001 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies callback validation is sanitized.
def test_callback_failure_outcomes_are_app_controlled() -> None:
    """Raw provider callback failures map to app-owned outcome values."""
    checks = TestCase()

    checks.assertEqual(callback_failure_outcome(
        has_error=True,
        has_attempt=True,
        has_code=True,
    ), "cancelled")
    checks.assertEqual(callback_failure_outcome(
        has_error=False,
        has_attempt=False,
        has_code=True,
    ), "expired")
    checks.assertEqual(callback_failure_outcome(
        has_error=False,
        has_attempt=True,
        has_code=False,
    ), "expired")
    checks.assertIsNone(callback_failure_outcome(
        has_error=False,
        has_attempt=True,
        has_code=True,
    ))


# feature_id=REQ-008 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies idle and absolute expiry boundaries.
def test_session_store_expires_at_idle_and_absolute_boundaries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Sessions expire exactly at idle and absolute lifetime boundaries."""
    checks = TestCase()
    base = datetime(2027, 1, 1, tzinfo=UTC)
    store = SessionStore()
    monkeypatch.setattr("api.session_store.utc_now", lambda: base)

    idle_session = store.create_session(
        issuer="https://provider.example",
        subject="idle-subject",
        display_name=None,
        token_material={},
    )
    absolute_session = store.create_session(
        issuer="https://provider.example",
        subject="absolute-subject",
        display_name=None,
        token_material={},
    )
    idle_session.last_seen_at = base - timedelta(minutes=30)
    absolute_session.expires_at = base

    checks.assertIsNone(store.get_session(idle_session.session_id))
    checks.assertIsNone(store.get_session(absolute_session.session_id))


# feature_id=REQ-008 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies audit logs permitted identifiers only.
@pytest.mark.asyncio
async def test_security_audit_excludes_callback_query_and_tokens(
    fake_provider: FakeIdentityProvider,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Callback audit records omit raw query, cookies and token material."""
    checks = TestCase()
    transport = ASGITransport(app=app)
    caplog.set_level("INFO", logger=auth_module.SECURITY_AUDIT_LOGGER)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        login_response = await client.get(
            "/auth/login",
            headers={"x-correlation-id": "corr-123"},
        )
        login_state = parse_qs(
            urlparse(login_response.headers["location"]).query,
        )["state"][0]
        await client.get(
            "/auth/callback"
            f"?code=secret-code&state={login_state}&raw=do-not-log",
            headers={"x-correlation-id": "corr-123"},
        )

    payloads = [
        json.loads(record.message)
        for record in caplog.records
        if record.name == auth_module.SECURITY_AUDIT_LOGGER
    ]
    accepted = next(
        payload
        for payload in payloads
        if payload["event_type"] == "callback_validation"
        and payload["outcome"] == "accepted"
    )
    checks.assertEqual(accepted["correlation_id"], "corr-123")
    checks.assertEqual(accepted["subject"], "immutable-subject")
    checks.assertEqual(accepted["retention_days"], 90)
    rendered = json.dumps(accepted)
    checks.assertNotIn("secret-code", rendered)
    checks.assertNotIn("raw=do-not-log", rendered)
    checks.assertNotIn(SESSION_COOKIE, rendered)
