"""Tests for local preview seed and login."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase

import pytest
from httpx import ASGITransport, AsyncClient

from api import auth as auth_module
from api import seed_demo_access
from api.main import app
from api.session_store import SessionStore

DEFAULT_LOGIN_VALUE = "local-demo-value"
NEW_LOGIN_VALUE = "new-demo-value"
UPDATED_LOGIN_VALUE = "updated-preview-value"


class FakePostgresCursor:
    """Tiny psycopg cursor stand-in for preview account tests."""

    def __init__(self, records: dict[str, dict[str, str]]) -> None:
        self.records = records
        self.rowcount = 0
        self.result: tuple[str, str, str, str, str] | None = None

    def execute(self, statement: str, params: tuple[str, ...] = ()) -> None:
        """Apply the small subset of SQL used by the preview adapter."""
        normalized_statement = " ".join(statement.lower().split())
        if normalized_statement.startswith("create table"):
            return
        if normalized_statement.startswith("select"):
            record = self.records.get(params[0])
            self.result = (
                (
                    record["email"],
                    record["normalized_email"],
                    record["role"],
                    record["subject"],
                    record["password_hash"],
                )
                if record is not None
                else None
            )
            return
        if normalized_statement.startswith("insert"):
            normalized_email = params[1]
            if normalized_email in self.records:
                self.rowcount = 0
                return
            self.records[normalized_email] = {
                "email": params[0],
                "normalized_email": normalized_email,
                "role": params[2],
                "subject": params[3],
                "password_hash": params[4],
            }
            self.rowcount = 1
            return
        if normalized_statement.startswith("update"):
            normalized_email = params[3]
            self.records[normalized_email].update(
                {
                    "email": params[0],
                    "role": params[1],
                    "password_hash": params[2],
                },
            )

    def fetchone(self) -> tuple[str, str, str, str, str] | None:
        """Return the selected account tuple."""
        return self.result

    def close(self) -> None:
        """Match the psycopg cursor API."""


class FakePostgresConnection:
    """Tiny psycopg connection stand-in for preview account tests."""

    def __init__(self) -> None:
        self.records: dict[str, dict[str, str]] = {}

    def cursor(self) -> FakePostgresCursor:
        """Return a cursor over shared fake records."""
        return FakePostgresCursor(self.records)

    def commit(self) -> None:
        """Match the psycopg connection API."""

    def rollback(self) -> None:
        """Match the psycopg connection API."""

    def close(self) -> None:
        """Match the psycopg connection API."""


def configure_preview_env(
    monkeypatch: pytest.MonkeyPatch,
    database_path: Path,
    *,
    password: str = DEFAULT_LOGIN_VALUE,
    show_credentials: bool = True,
) -> None:
    """Set isolated local-preview environment for tests."""
    monkeypatch.setenv("BUILDIQ_PREVIEW_MODE", "local")
    monkeypatch.delenv("BUILDIQ_ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("NODE_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PREVIEW_SQLITE_PATH", str(database_path))
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", "Admin@Example.test")
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", password)
    monkeypatch.setenv("SEED_ADMIN_ROLE", "workspace_owner")
    monkeypatch.setenv(
        "SHOW_LOGIN_CREDENTIALS",
        "true" if show_credentials else "false",
    )
    monkeypatch.delenv("SEED_ADMIN_FORCE_RESET", raising=False)


def count_accounts(database_path: Path) -> int:
    """Return the number of seeded preview accounts."""
    with sqlite3.connect(database_path) as connection:
        return int(
            connection.execute(
                "SELECT COUNT(*) FROM preview_account",
            ).fetchone()[0],
        )


async def preview_login(email: str, password: str) -> tuple[int, dict[str, object]]:
    """Submit a preview login and return its status and session body."""
    transport = ASGITransport(app=app)
    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        login_response = await client.post(
            "/api/preview/login",
            headers={"origin": "https://testserver"},
            json={"email": email, "password": password},
        )
        session_response = await client.get("/api/session")
    return login_response.status_code, session_response.json()


@pytest.fixture(autouse=True)
def reset_session_store() -> None:
    """Reset preview-created sessions between tests."""
    store = SessionStore()
    app.dependency_overrides[auth_module.get_session_store] = (
        lambda: store
    )
    yield
    app.dependency_overrides.pop(auth_module.get_session_store, None)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-003 verifies SQLite seed and preview auth.
@pytest.mark.asyncio
async def test_sqlite_seed_creates_account_that_can_preview_login(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fresh SQLite fallback seed creates an authenticating account."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    configure_preview_env(monkeypatch, database_path)

    exit_code = seed_demo_access.main()
    status_code, session_body = await preview_login(
        "admin@example.test",
        DEFAULT_LOGIN_VALUE,
    )

    checks.assertEqual(exit_code, 0)
    checks.assertEqual(count_accounts(database_path), 1)
    checks.assertEqual(status_code, 200)
    checks.assertIs(session_body["authenticated"], True)
    checks.assertEqual(session_body["display_name"], "Admin@Example.test")


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-004 verifies rerun idempotency without force reset.
@pytest.mark.asyncio
async def test_sqlite_seed_rerun_does_not_duplicate_or_reset_password(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Rerunning seed leaves the existing account and password unchanged."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    configure_preview_env(monkeypatch, database_path)
    first_exit_code = seed_demo_access.main()
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", NEW_LOGIN_VALUE)
    second_exit_code = seed_demo_access.main()

    new_password_status, _ = await preview_login(
        "admin@example.test",
        NEW_LOGIN_VALUE,
    )
    old_password_status, session_body = await preview_login(
        "admin@example.test",
        DEFAULT_LOGIN_VALUE,
    )

    checks.assertEqual(first_exit_code, 0)
    checks.assertEqual(second_exit_code, 0)
    checks.assertEqual(count_accounts(database_path), 1)
    checks.assertEqual(new_password_status, 401)
    checks.assertEqual(old_password_status, 200)
    checks.assertIs(session_body["authenticated"], True)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-004 verifies DATABASE_URL selects PostgreSQL.
@pytest.mark.asyncio
async def test_database_url_seed_and_login_use_postgres_adapter(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """DATABASE_URL routes seed and login through the PostgreSQL adapter."""
    checks = TestCase()
    connection = FakePostgresConnection()
    configure_preview_env(monkeypatch, tmp_path / "unused.sqlite3")
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:credential@db/app")
    monkeypatch.setitem(
        sys.modules,
        "psycopg",
        SimpleNamespace(connect=lambda _: connection),
    )

    first_exit_code = seed_demo_access.main()
    second_exit_code = seed_demo_access.main()
    status_code, session_body = await preview_login(
        "admin@example.test",
        DEFAULT_LOGIN_VALUE,
    )

    checks.assertEqual(first_exit_code, 0)
    checks.assertEqual(second_exit_code, 0)
    checks.assertEqual(len(connection.records), 1)
    checks.assertEqual(status_code, 200)
    checks.assertIs(session_body["authenticated"], True)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-005 verifies unsafe mode fails without secrets.
def test_seed_fails_closed_in_production_without_printing_password(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Unsafe environment combinations produce redacted diagnostics."""
    checks = TestCase()
    configure_preview_env(monkeypatch, tmp_path / "preview.sqlite3")
    monkeypatch.setenv("BUILDIQ_ENV", "production")

    exit_code = seed_demo_access.main()
    captured = capsys.readouterr()

    checks.assertEqual(exit_code, 1)
    checks.assertIn("BUILDIQ_PREVIEW_MODE=local", captured.err)
    checks.assertNotIn(DEFAULT_LOGIN_VALUE, captured.err)
    checks.assertNotIn("Admin@Example.test", captured.err)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-006 verifies display flag is independent of sign-in.
@pytest.mark.asyncio
async def test_credentials_endpoint_hides_values_but_login_still_works(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Disabling display hides credentials without disabling login."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    configure_preview_env(
        monkeypatch,
        database_path,
        show_credentials=False,
    )
    seed_demo_access.main()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        credentials_response = await client.get(
            "/api/preview/login-credentials",
        )
        login_response = await client.post(
            "/api/preview/login",
            headers={"origin": "https://testserver"},
            json={
                "email": "admin@example.test",
                "password": DEFAULT_LOGIN_VALUE,
            },
        )

    checks.assertEqual(credentials_response.status_code, 404)
    checks.assertNotIn(DEFAULT_LOGIN_VALUE, credentials_response.text)
    checks.assertEqual(login_response.status_code, 200)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-004 verifies explicit force reset behavior.
@pytest.mark.asyncio
async def test_seed_force_reset_updates_existing_preview_password(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Force reset changes the password only when explicitly enabled."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    configure_preview_env(monkeypatch, database_path)
    first_exit_code = seed_demo_access.main()
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", UPDATED_LOGIN_VALUE)
    monkeypatch.setenv("SEED_ADMIN_FORCE_RESET", "true")
    second_exit_code = seed_demo_access.main()

    old_password_status, _ = await preview_login(
        "admin@example.test",
        DEFAULT_LOGIN_VALUE,
    )
    new_password_status, session_body = await preview_login(
        "admin@example.test",
        UPDATED_LOGIN_VALUE,
    )

    checks.assertEqual(first_exit_code, 0)
    checks.assertEqual(second_exit_code, 0)
    checks.assertEqual(count_accounts(database_path), 1)
    checks.assertEqual(old_password_status, 401)
    checks.assertEqual(new_password_status, 200)
    checks.assertIs(session_body["authenticated"], True)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-002 ac_id=AC-006 verifies credentials display when enabled.
@pytest.mark.asyncio
async def test_credentials_endpoint_returns_configured_values_when_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Credential display returns configured values only in local preview."""
    checks = TestCase()
    configure_preview_env(monkeypatch, tmp_path / "preview.sqlite3")
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
        follow_redirects=False,
    ) as client:
        response = await client.get("/api/preview/login-credentials")

    checks.assertEqual(response.status_code, 200)
    checks.assertEqual(
        response.json(),
        {
            "email": "Admin@Example.test",
            "role": "workspace_owner",
            "password": DEFAULT_LOGIN_VALUE,
        },
    )
    checks.assertEqual(response.headers["cache-control"], "private, no-store")
