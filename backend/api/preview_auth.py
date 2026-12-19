"""Local preview login adapter and demo-account persistence."""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from urllib.parse import urlparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field

from api.auth import (
    DASHBOARD_PATH,
    SessionStoreDependency,
    attach_session_cookie,
    no_store,
)
from api.passwords import PasswordHashError, verify_password

PREVIEW_ISSUER = "buildiq-local-preview"
DEFAULT_ROLE = "preview_admin"
TRUE_VALUES = {"1", "true", "yes", "on"}
LOCAL_PREVIEW_VALUES = TRUE_VALUES | {"local", "preview", "local_preview"}
UNSAFE_ENVIRONMENTS = {"production", "prod", "staging", "stage"}
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS preview_account (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL,
    normalized_email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    subject TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""
POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS preview_account (
    id BIGSERIAL PRIMARY KEY,
    email TEXT NOT NULL,
    normalized_email TEXT NOT NULL UNIQUE,
    role TEXT NOT NULL,
    subject TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
)
"""

router = APIRouter(prefix="/api/preview", tags=["preview"])


class PreviewConfigurationError(Exception):
    """Raised when preview identity would run in an unsafe mode."""


class PreviewAccountStoreError(Exception):
    """Raised when account persistence fails."""


class PreviewLoginRequest(BaseModel):
    """Preview login credentials accepted from the app origin only."""

    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1)


class PreviewCredentialsResponse(BaseModel):
    """Display-only local preview credentials."""

    email: str
    role: str
    password: str


@dataclass(frozen=True)
class PreviewAccount:
    """Stored preview account record."""

    email: str
    normalized_email: str
    role: str
    subject: str
    password_hash: str


class Connection(Protocol):
    """Small shared protocol for sqlite and psycopg connections."""

    def cursor(self) -> object:
        """Return a database cursor."""

    def commit(self) -> None:
        """Commit the active transaction."""

    def rollback(self) -> None:
        """Roll back the active transaction."""

    def close(self) -> None:
        """Close the database connection."""


def local_preview_enabled(environ: dict[str, str] | None = None) -> bool:
    """Return whether explicitly configured local preview mode is safe."""
    values = environ if environ is not None else os.environ
    deployment = _first_environment_value(
        values,
        ("BUILDIQ_ENV", "APP_ENV", "ENVIRONMENT", "NODE_ENV"),
    )
    if deployment.lower() in UNSAFE_ENVIRONMENTS:
        return False
    mode = values.get("BUILDIQ_PREVIEW_MODE", "")
    return mode.strip().lower() in LOCAL_PREVIEW_VALUES


def assert_local_preview(environ: dict[str, str] | None = None) -> None:
    """Fail closed if preview identity is requested outside local preview."""
    if not local_preview_enabled(environ):
        raise PreviewConfigurationError(
            "Local preview login requires BUILDIQ_PREVIEW_MODE=local and must "
            "not run with BUILDIQ_ENV, APP_ENV, ENVIRONMENT or NODE_ENV set "
            "to staging or production.",
        )


def show_login_credentials_enabled() -> bool:
    """Return whether the backend may disclose local preview credentials."""
    return _truthy(os.getenv("SHOW_LOGIN_CREDENTIALS", ""))


def seed_initial_login_enabled() -> bool:
    """Return whether account seeding was explicitly requested."""
    return _truthy(os.getenv("SEED_INITIAL_LOGIN", ""))


def force_reset_enabled() -> bool:
    """Return whether seeding may update an existing password hash."""
    return _truthy(os.getenv("SEED_ADMIN_FORCE_RESET", ""))


def configured_email() -> str:
    """Return the configured preview account email."""
    return os.getenv("SEED_ADMIN_EMAIL", "").strip()


def configured_password() -> str:
    """Return the configured preview account password."""
    return os.getenv("SEED_ADMIN_PASSWORD", "")


def configured_role() -> str:
    """Return the configured display-only preview account role."""
    return os.getenv("SEED_ADMIN_ROLE", DEFAULT_ROLE).strip() or DEFAULT_ROLE


def normalize_email(email: str) -> str:
    """Normalize email for unique account lookup."""
    return email.strip().casefold()


def email_is_valid(email: str) -> bool:
    """Return whether a configured preview email has a valid shape."""
    return bool(EMAIL_PATTERN.fullmatch(email.strip()))


def stable_subject(normalized_email: str) -> str:
    """Return a stable preview-only subject for an email address."""
    digest = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
    return f"preview:{digest}"


@contextmanager
def account_connection() -> Iterator[tuple[Connection, str]]:
    """Open the configured account database."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if database_url:
        scheme = urlparse(database_url).scheme
        if scheme in {"postgres", "postgresql"}:
            try:
                import psycopg
            except ImportError as exc:
                raise PreviewAccountStoreError(
                    "PostgreSQL preview login requires psycopg to be installed.",
                ) from exc
            try:
                connection = psycopg.connect(database_url)
            except _database_error_types() as exc:
                raise PreviewAccountStoreError(
                    "Could not connect to the configured PostgreSQL database.",
                ) from exc
            try:
                yield connection, "postgres"
            finally:
                connection.close()
            return
        raise PreviewAccountStoreError(
            "DATABASE_URL must use a postgresql:// or postgres:// URL.",
        )

    sqlite_path = _sqlite_path()
    try:
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(sqlite_path)
        connection.row_factory = sqlite3.Row
    except OSError as exc:
        raise PreviewAccountStoreError(
            "Could not create the local SQLite preview database directory.",
        ) from exc
    except sqlite3.Error as exc:
        raise PreviewAccountStoreError(
            "Could not open the local SQLite preview database.",
        ) from exc
    try:
        yield connection, "sqlite"
    finally:
        connection.close()


def initialize_schema(connection: Connection, dialect: str) -> None:
    """Create the preview account table when it is missing."""
    statement = POSTGRES_SCHEMA if dialect == "postgres" else SQLITE_SCHEMA
    try:
        with _cursor(connection) as cursor:
            cursor.execute(statement)
        connection.commit()
    except _database_error_types() as exc:
        _rollback(connection)
        raise PreviewAccountStoreError(
            "Could not initialize the preview account table.",
        ) from exc


def find_account(
    connection: Connection,
    dialect: str,
    email: str,
) -> PreviewAccount | None:
    """Find a preview account by normalized email."""
    normalized_email = normalize_email(email)
    statement = (
        "SELECT email, normalized_email, role, subject, password_hash "
        "FROM preview_account WHERE normalized_email = %s"
        if dialect == "postgres"
        else "SELECT email, normalized_email, role, subject, password_hash "
        "FROM preview_account WHERE normalized_email = ?"
    )
    try:
        with _cursor(connection) as cursor:
            cursor.execute(statement, (normalized_email,))
            row = cursor.fetchone()
    except _database_error_types() as exc:
        raise PreviewAccountStoreError(
            "Could not read the preview account.",
        ) from exc
    if row is None:
        return None
    return _row_to_account(row)


def insert_account(
    connection: Connection,
    dialect: str,
    *,
    email: str,
    role: str,
    password_hash: str,
) -> bool:
    """Insert a preview account if one does not already exist."""
    normalized_email = normalize_email(email)
    subject = stable_subject(normalized_email)
    statement = (
        "INSERT INTO preview_account "
        "(email, normalized_email, role, subject, password_hash) "
        "VALUES (%s, %s, %s, %s, %s) "
        "ON CONFLICT (normalized_email) DO NOTHING"
        if dialect == "postgres"
        else "INSERT OR IGNORE INTO preview_account "
        "(email, normalized_email, role, subject, password_hash) "
        "VALUES (?, ?, ?, ?, ?)"
    )
    try:
        with _cursor(connection) as cursor:
            cursor.execute(
                statement,
                (email, normalized_email, role, subject, password_hash),
            )
            inserted = cursor.rowcount == 1
        connection.commit()
    except _database_error_types() as exc:
        _rollback(connection)
        raise PreviewAccountStoreError(
            "Could not create the preview account.",
        ) from exc
    return inserted


def reset_account_password(
    connection: Connection,
    dialect: str,
    *,
    email: str,
    role: str,
    password_hash: str,
) -> None:
    """Update an existing account only when force reset was requested."""
    normalized_email = normalize_email(email)
    statement = (
        "UPDATE preview_account SET email = %s, role = %s, "
        "password_hash = %s, updated_at = NOW() "
        "WHERE normalized_email = %s"
        if dialect == "postgres"
        else "UPDATE preview_account SET email = ?, role = ?, "
        "password_hash = ?, updated_at = CURRENT_TIMESTAMP "
        "WHERE normalized_email = ?"
    )
    try:
        with _cursor(connection) as cursor:
            cursor.execute(
                statement,
                (email, role, password_hash, normalized_email),
            )
        connection.commit()
    except _database_error_types() as exc:
        _rollback(connection)
        raise PreviewAccountStoreError(
            "Could not reset the preview account password.",
        ) from exc


@router.post("/login")
def preview_login(
    request: Request,
    login_request: PreviewLoginRequest,
    session_store: SessionStoreDependency,
) -> Response:
    """Authenticate a local preview account and create an app session."""
    try:
        assert_local_preview()
    except PreviewConfigurationError:
        return _unavailable()
    if not _is_same_origin(request):
        return no_store(JSONResponse({"detail": "Forbidden"}, status_code=403))

    account = _load_account(login_request.email)
    if account is None:
        return _invalid_login()
    try:
        password_valid = verify_password(
            login_request.password,
            account.password_hash,
        )
    except PasswordHashError:
        password_valid = False
    if not password_valid:
        return _invalid_login()

    session = session_store.create_session(
        issuer=PREVIEW_ISSUER,
        subject=account.subject,
        display_name=account.email,
        token_material={"preview_role": account.role},
    )
    response = JSONResponse({
        "authenticated": True,
        "redirectTo": DASHBOARD_PATH,
    })
    attach_session_cookie(response, session.session_id)
    return no_store(response)


@router.get(
    "/login-credentials",
    response_model=PreviewCredentialsResponse,
)
async def preview_login_credentials() -> Response:
    """Return local preview credentials only when display is enabled."""
    try:
        assert_local_preview()
    except PreviewConfigurationError:
        return _unavailable()
    if not show_login_credentials_enabled():
        return _unavailable()
    email = configured_email()
    password = configured_password()
    if not email or not password:
        return _unavailable()
    return no_store(
        JSONResponse(
            {
                "email": email,
                "role": configured_role(),
                "password": password,
            },
        ),
    )


def _load_account(email: str) -> PreviewAccount | None:
    try:
        with account_connection() as (connection, dialect):
            initialize_schema(connection, dialect)
            return find_account(connection, dialect, email)
    except PreviewAccountStoreError:
        return None


def _invalid_login() -> Response:
    return no_store(
        JSONResponse({"detail": "Invalid email or password"}, status_code=401),
    )


def _unavailable() -> Response:
    return no_store(
        JSONResponse({"detail": "Preview login unavailable"}, status_code=404),
    )


def _is_same_origin(request: Request) -> bool:
    expected = f"{request.url.scheme}://{request.url.netloc}"
    origin = request.headers.get("origin")
    if origin:
        return origin == expected
    referer = request.headers.get("referer")
    if referer:
        return referer.startswith(f"{expected}/")
    return False


def _sqlite_path() -> Path:
    configured = os.getenv("PREVIEW_SQLITE_PATH", "").strip()
    if configured:
        return Path(configured).expanduser().resolve()
    return Path(__file__).resolve().parents[1] / ".preview" / (
        "demo_access.sqlite3"
    )


def _first_environment_value(
    values: dict[str, str],
    names: tuple[str, ...],
) -> str:
    for name in names:
        value = values.get(name, "").strip()
        if value:
            return value
    return ""


def _truthy(value: str) -> bool:
    return value.strip().lower() in TRUE_VALUES


def _row_to_account(row: object) -> PreviewAccount:
    if isinstance(row, sqlite3.Row):
        return PreviewAccount(
            email=row["email"],
            normalized_email=row["normalized_email"],
            role=row["role"],
            subject=row["subject"],
            password_hash=row["password_hash"],
        )
    values = tuple(row)  # type: ignore[arg-type]
    return PreviewAccount(
        email=str(values[0]),
        normalized_email=str(values[1]),
        role=str(values[2]),
        subject=str(values[3]),
        password_hash=str(values[4]),
    )


@contextmanager
def _cursor(connection: Connection) -> Iterator[object]:
    cursor = connection.cursor()
    try:
        yield cursor
    finally:
        close = getattr(cursor, "close", None)
        if close is not None:
            close()


def _rollback(connection: Connection) -> None:
    try:
        connection.rollback()
    except _database_error_types():
        return


def _database_error_types() -> tuple[type[Exception], ...]:
    error_types: list[type[Exception]] = [sqlite3.Error]
    try:
        import psycopg
    except ImportError:
        return tuple(error_types)
    psycopg_error = getattr(psycopg, "Error", None)
    if isinstance(psycopg_error, type) and issubclass(
        psycopg_error,
        Exception,
    ):
        error_types.append(psycopg_error)
    return tuple(error_types)


__all__ = [
    "PREVIEW_ISSUER",
    "PreviewAccount",
    "PreviewAccountStoreError",
    "PreviewConfigurationError",
    "account_connection",
    "assert_local_preview",
    "configured_email",
    "configured_password",
    "configured_role",
    "email_is_valid",
    "find_account",
    "force_reset_enabled",
    "initialize_schema",
    "insert_account",
    "local_preview_enabled",
    "normalize_email",
    "reset_account_password",
    "router",
    "seed_initial_login_enabled",
    "show_login_credentials_enabled",
]
