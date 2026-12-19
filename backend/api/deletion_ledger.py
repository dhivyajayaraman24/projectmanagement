"""Durable deletion marker storage separate from live task rows."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from api.task_repository import OwnerKey

LEDGER_SCHEMA = """
CREATE TABLE IF NOT EXISTS task_deletion_marker (
    task_id TEXT PRIMARY KEY,
    owner_issuer TEXT NOT NULL,
    owner_subject TEXT NOT NULL,
    state TEXT NOT NULL CHECK (state IN ('intent', 'completed')),
    intent_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    completed_at TEXT NULL,
    restore_hold INTEGER NOT NULL DEFAULT 0,
    last_verified_at TEXT NULL
);

CREATE INDEX IF NOT EXISTS idx_task_deletion_marker_owner
ON task_deletion_marker (owner_issuer, owner_subject);
"""


class DeletionLedgerError(Exception):
    """Raised when deletion marker state cannot be trusted."""


@dataclass(frozen=True)
class DeletionMarker:
    """Minimal durable proof that a task ID must stay deleted."""

    task_id: str
    owner: OwnerKey
    state: str
    restore_hold: bool


class DeletionLedger:
    """Independent persistence for task deletion intents and completion."""

    def __init__(self, ledger_url: str | None = None) -> None:
        self.ledger_url = ledger_url or self._ledger_url_from_env()
        self._driver = self._driver_from_url(self.ledger_url)
        self._ensure_schema()

    def record_intent(self, owner: OwnerKey, task_id: str) -> None:
        """Persist intent before any live task row is removed."""
        query = (
            "INSERT INTO task_deletion_marker ("
            "task_id, owner_issuer, owner_subject, state"
            ") VALUES (?, ?, ?, 'intent') "
            "ON CONFLICT(task_id) DO UPDATE SET "
            "state = CASE "
            "WHEN task_deletion_marker.state = 'completed' "
            "THEN 'completed' ELSE 'intent' END"
        )
        self._execute(
            query,
            [task_id, owner.issuer, owner.subject],
            "deletion intent write failed",
        )

    def mark_completed(self, owner: OwnerKey, task_id: str) -> None:
        """Mark a deletion complete while retaining the durable marker."""
        query = (
            "UPDATE task_deletion_marker SET "
            "state = 'completed', "
            "completed_at = COALESCE(completed_at, CURRENT_TIMESTAMP), "
            "last_verified_at = CURRENT_TIMESTAMP "
            "WHERE task_id = ? AND owner_issuer = ? AND owner_subject = ?"
        )
        row_count = self._execute(
            query,
            [task_id, owner.issuer, owner.subject],
            "deletion completion write failed",
        )
        if row_count != 1:
            raise DeletionLedgerError("deletion completion was not confirmed")

    def has_marker(self, owner: OwnerKey, task_id: str) -> bool:
        """Return whether this owner has a marker for the task ID."""
        query = (
            "SELECT task_id FROM task_deletion_marker "
            "WHERE task_id = ? AND owner_issuer = ? AND owner_subject = ?"
        )
        return self._fetch_one(
            query,
            [task_id, owner.issuer, owner.subject],
        ) is not None

    def list_markers(self) -> list[DeletionMarker]:
        """Return every marker retained for restore replay."""
        rows = self._fetch_all(
            "SELECT task_id, owner_issuer, owner_subject, state, "
            "restore_hold FROM task_deletion_marker ORDER BY task_id",
            [],
        )
        return [self._marker_from_row(row) for row in rows]

    def protect_restore_markers(self, enabled: bool) -> None:
        """Hold markers while a restore can reintroduce deleted rows."""
        value = 1 if enabled else 0
        self._execute(
            "UPDATE task_deletion_marker SET restore_hold = ?",
            [value],
            "restore marker protection failed",
        )

    def mark_verified(self, owner: OwnerKey, task_id: str) -> None:
        """Record restore replay verification without expiring the marker."""
        self._execute(
            "UPDATE task_deletion_marker SET "
            "last_verified_at = CURRENT_TIMESTAMP "
            "WHERE task_id = ? AND owner_issuer = ? AND owner_subject = ?",
            [task_id, owner.issuer, owner.subject],
            "deletion marker verification failed",
        )

    @classmethod
    def _ledger_url_from_env(cls) -> str:
        ledger_url = os.getenv("DELETION_LEDGER_URL")
        if ledger_url:
            return ledger_url
        ledger_path = Path(__file__).resolve().parents[1]
        return f"sqlite:///{ledger_path / 'deletion_ledger.sqlite3'}"

    @staticmethod
    def _driver_from_url(ledger_url: str) -> str:
        parsed = urlparse(ledger_url)
        if parsed.scheme in {"postgres", "postgresql"}:
            return "postgres"
        if parsed.scheme in {"sqlite", "sqlite3"}:
            return "sqlite"
        raise DeletionLedgerError("unsupported deletion ledger URL")

    def _ensure_schema(self) -> None:
        try:
            with self._connection() as connection:
                if self._driver == "sqlite":
                    connection.executescript(LEDGER_SCHEMA)
                else:
                    for statement in LEDGER_SCHEMA.split(";"):
                        if statement.strip():
                            connection.execute(statement)
                    connection.commit()
        except (PostgresError, sqlite3.Error) as exc:
            raise DeletionLedgerError("ledger initialization failed") from exc

    def _execute(
        self,
        query: str,
        values: list[Any],
        error_message: str,
    ) -> int:
        try:
            with self._connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                connection.commit()
                return int(cursor.rowcount)
        except (PostgresError, sqlite3.Error) as exc:
            raise DeletionLedgerError(error_message) from exc

    def _fetch_one(
        self,
        query: str,
        values: list[Any],
    ) -> sqlite3.Row | dict[str, Any] | None:
        try:
            with self._connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                return cursor.fetchone()
        except (PostgresError, sqlite3.Error) as exc:
            raise DeletionLedgerError("ledger read failed") from exc

    def _fetch_all(
        self,
        query: str,
        values: list[Any],
    ) -> list[sqlite3.Row | dict[str, Any]]:
        try:
            with self._connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                return list(cursor.fetchall())
        except (PostgresError, sqlite3.Error) as exc:
            raise DeletionLedgerError("ledger read failed") from exc

    def _connection(self) -> Any:
        if self._driver == "postgres":
            return self._postgres_connection()
        parsed = urlparse(self.ledger_url)
        connection = sqlite3.connect(parsed.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _postgres_connection(self) -> Any:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise DeletionLedgerError("PostgreSQL driver is unavailable") from exc
        return psycopg.connect(self.ledger_url, row_factory=dict_row)

    def _format_query(self, query: str) -> str:
        if self._driver == "postgres":
            return query.replace("?", "%s")
        return query

    @staticmethod
    def _marker_from_row(row: sqlite3.Row | dict[str, Any]) -> DeletionMarker:
        return DeletionMarker(
            task_id=row["task_id"],
            owner=OwnerKey(
                issuer=row["owner_issuer"],
                subject=row["owner_subject"],
            ),
            state=row["state"],
            restore_hold=bool(row["restore_hold"]),
        )


try:
    from psycopg import Error as PostgresError
except ImportError:
    PostgresError = sqlite3.Error


__all__ = [
    "DeletionLedger",
    "DeletionLedgerError",
    "DeletionMarker",
]
