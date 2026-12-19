"""Seed the local preview login account."""

from __future__ import annotations

import sys

from api.passwords import hash_password
from api.preview_auth import (
    PreviewAccountStoreError,
    PreviewConfigurationError,
    account_connection,
    assert_local_preview,
    configured_email,
    configured_password,
    configured_role,
    email_is_valid,
    find_account,
    force_reset_enabled,
    initialize_schema,
    insert_account,
    reset_account_password,
    seed_initial_login_enabled,
)


def main() -> int:
    """Run the seed command and return a process exit code."""
    if not seed_initial_login_enabled():
        print("SEED_INITIAL_LOGIN is not true; preview account seed skipped.")
        return 0
    try:
        assert_local_preview()
        email = _valid_email(configured_email())
        password = configured_password()
        role = configured_role()
        if not password:
            raise PreviewConfigurationError(
                "SEED_ADMIN_PASSWORD is required when seeding preview login.",
            )
        with account_connection() as (connection, dialect):
            initialize_schema(connection, dialect)
            existing = find_account(connection, dialect, email)
            if existing is None:
                insert_account(
                    connection,
                    dialect,
                    email=email,
                    role=role,
                    password_hash=hash_password(password),
                )
                print("Preview account created.")
                return 0
            if force_reset_enabled():
                reset_account_password(
                    connection,
                    dialect,
                    email=email,
                    role=role,
                    password_hash=hash_password(password),
                )
                print("Preview account password reset.")
                return 0
            print("Preview account already exists; no changes made.")
            return 0
    except (PreviewConfigurationError, PreviewAccountStoreError) as exc:
        print(f"Preview seed failed: {exc}", file=sys.stderr)
        return 1


def _valid_email(email: str) -> str:
    if not email:
        raise PreviewConfigurationError(
            "SEED_ADMIN_EMAIL is required when seeding preview login.",
        )
    if not email_is_valid(email):
        raise PreviewConfigurationError(
            "SEED_ADMIN_EMAIL must be a valid email address.",
        )
    return email


if __name__ == "__main__":
    raise SystemExit(main())
