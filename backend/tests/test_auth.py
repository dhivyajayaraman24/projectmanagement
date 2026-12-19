"""Tests for managed identity and session-aware entry."""

from unittest import TestCase
from urllib.parse import parse_qs, urlparse

import pytest
from httpx import ASGITransport, AsyncClient

from api import auth as auth_module
from api.identity_provider import ProviderIdentity
from api.main import app
from api.session_store import AuthAttempt, SessionStore


class FakeIdentityProvider:
    """Deterministic identity provider used by auth route tests."""

    def __init__(self) -> None:
        self.authorization_calls = 0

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
def fake_provider_fixture(monkeypatch: pytest.MonkeyPatch) -> FakeIdentityProvider:
    """Reset auth globals for each test."""
    provider = FakeIdentityProvider()
    monkeypatch.setattr(auth_module, "store", SessionStore())
    monkeypatch.setattr(auth_module, "identity_provider", provider)
    return provider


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
    checks.assertIsNone(auth_module.store.consume_attempt(login_state))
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
