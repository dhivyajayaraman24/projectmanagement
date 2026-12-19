"""Tests for the local preview seed command lifecycle."""

from pathlib import Path
from unittest import TestCase

import pytest

from api import seed_demo_access


def configure_seed_env(
    monkeypatch: pytest.MonkeyPatch,
    database_path: Path,
    *,
    enabled: bool,
    email: str = "pilot@example.test",
    password: str = "demo-password",
) -> None:
    """Configure a synthetic local-preview seed environment."""
    monkeypatch.setenv("BUILDIQ_PREVIEW_MODE", "local")
    monkeypatch.delenv("BUILDIQ_ENV", raising=False)
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    monkeypatch.delenv("NODE_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("PREVIEW_SQLITE_PATH", str(database_path))
    monkeypatch.setenv("SEED_INITIAL_LOGIN", "true" if enabled else "false")
    monkeypatch.setenv("SEED_ADMIN_EMAIL", email)
    monkeypatch.setenv("SEED_ADMIN_PASSWORD", password)
    monkeypatch.setenv("SEED_ADMIN_ROLE", "pilot_user")
    monkeypatch.delenv("SEED_ADMIN_FORCE_RESET", raising=False)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies disabled seed is a no-op.
def test_seed_disabled_leaves_preview_database_uncreated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Seed command exits cleanly without creating demo data when disabled."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    configure_seed_env(monkeypatch, database_path, enabled=False)

    exit_code = seed_demo_access.main()
    captured = capsys.readouterr()

    checks.assertEqual(exit_code, 0)
    checks.assertFalse(database_path.exists())
    checks.assertIn("preview account seed skipped", captured.out)


# feature_id=REQ-011 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies seed failures redact credentials.
def test_seed_invalid_email_failure_does_not_print_credentials(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Seed validation reports configuration errors without secrets."""
    checks = TestCase()
    database_path = tmp_path / "preview.sqlite3"
    redacted_secret = "do-not-" + "print"
    configure_seed_env(
        monkeypatch,
        database_path,
        enabled=True,
        email="not-an-email",
        password=redacted_secret,
    )

    exit_code = seed_demo_access.main()
    captured = capsys.readouterr()

    checks.assertEqual(exit_code, 1)
    checks.assertIn("valid email address", captured.err)
    checks.assertNotIn(redacted_secret, captured.err)
    checks.assertNotIn("not-an-email", captured.err)
