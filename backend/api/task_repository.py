"""Owner-scoped task persistence."""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from api.task_models import Priority, TaskResponse

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS task (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    owner_issuer TEXT NOT NULL,
    owner_subject TEXT NOT NULL,
    title TEXT NOT NULL CHECK (length(trim(title)) > 0),
    description TEXT NULL,
    due_date TEXT NULL CHECK (
        due_date IS NULL
        OR due_date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    priority TEXT NOT NULL CHECK (priority IN ('Low', 'Medium', 'High')),
    status TEXT NOT NULL CHECK (status IN ('Pending', 'Completed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_task_owner_listing
ON task (owner_issuer, owner_subject, id);
"""


class TaskRepositoryError(Exception):
    """Raised when persistence fails and details must stay server-side."""


@dataclass(frozen=True)
class OwnerKey:
    """Immutable owner key from the verified session."""

    issuer: str
    subject: str


class TaskRepository:
    """Repository for confidential owner-scoped tasks."""

    def __init__(self, database_url: str | None = None) -> None:
        self.database_url = database_url or self._database_url_from_env()
        self._driver = self._driver_from_url(self.database_url)
        self._ensure_schema()

    def list_tasks(self, owner: OwnerKey) -> list[TaskResponse]:
        """Return every task visible to the owner."""
        query = (
            "SELECT id, title, description, due_date, priority, status "
            "FROM task WHERE owner_issuer = ? AND owner_subject = ? "
            "ORDER BY id"
        )
        rows = self._fetch_all(query, [owner.issuer, owner.subject])
        return [self._task_from_row(row) for row in rows]

    def create_task(
        self,
        *,
        owner: OwnerKey,
        title: str,
        description: str | None,
        due_date: date | None,
        priority: Priority,
    ) -> TaskResponse:
        """Create a server-owned Pending task and return the commit."""
        values = [
            owner.issuer,
            owner.subject,
            title,
            description,
            self._date_to_database(due_date),
            priority,
            "Pending",
        ]
        if self._driver == "postgres":
            query = (
                "INSERT INTO task ("
                "owner_issuer, owner_subject, title, description, due_date, "
                "priority, status"
                ") VALUES (?, ?, ?, ?, ?, ?, ?) "
                "RETURNING id, title, description, due_date, priority, status"
            )
            row = self._fetch_one(query, values, commit=True)
            if row is None:
                raise TaskRepositoryError("task create did not return a row")
            return self._task_from_row(row)

        query = (
            "INSERT INTO task ("
            "owner_issuer, owner_subject, title, description, due_date, "
            "priority, status"
            ") VALUES (?, ?, ?, ?, ?, ?, ?)"
        )
        task_id = self._execute_insert(query, values)
        task = self.get_task(owner, str(task_id))
        if task is None:
            raise TaskRepositoryError("task create was not committed")
        return task

    def delete_task(self, owner: OwnerKey, task_id: str) -> bool:
        """Hard-delete one owned task and return after the commit."""
        if not self._is_valid_id(task_id):
            return False
        query = (
            "DELETE FROM task "
            "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?"
        )
        count = self._execute_delete(
            query,
            [owner.issuer, owner.subject, int(task_id)],
        )
        return count == 1

    def update_task(
        self,
        *,
        owner: OwnerKey,
        task_id: str,
        changes: dict[str, Any],
    ) -> TaskResponse | None:
        """Apply allowed field changes and return the committed task."""
        if not self._is_valid_id(task_id):
            return None
        if not changes:
            return self.get_task(owner, task_id)

        count = self._execute_field_updates(
            owner=owner,
            task_id=int(task_id),
            changes=changes,
        )
        if count == 0:
            return None
        return self.get_task(owner, task_id)

    def get_task(self, owner: OwnerKey, task_id: str) -> TaskResponse | None:
        """Return one owned task, or None for missing and foreign IDs."""
        if not self._is_valid_id(task_id):
            return None
        query = (
            "SELECT id, title, description, due_date, priority, status "
            "FROM task WHERE owner_issuer = ? AND owner_subject = ? AND id = ?"
        )
        row = self._fetch_one(
            query,
            [owner.issuer, owner.subject, int(task_id)],
            commit=False,
        )
        return self._task_from_row(row) if row is not None else None

    @classmethod
    def _database_url_from_env(cls) -> str:
        database_url = os.getenv("DATABASE_URL")
        if database_url:
            return database_url

        environment = os.getenv("APP_ENV", os.getenv("ENVIRONMENT", "preview"))
        if environment.lower() in {"prod", "production", "staging"}:
            raise TaskRepositoryError("DATABASE_URL is required")

        database_path = Path(__file__).resolve().parents[1] / "tasks.sqlite3"
        return f"sqlite:///{database_path}"

    @staticmethod
    def _driver_from_url(database_url: str) -> str:
        parsed = urlparse(database_url)
        if parsed.scheme in {"postgres", "postgresql"}:
            return "postgres"
        if parsed.scheme in {"sqlite", "sqlite3"}:
            return "sqlite"
        raise TaskRepositoryError("unsupported database URL")

    def _ensure_schema(self) -> None:
        if self._driver != "sqlite":
            return
        try:
            with self._managed_connection() as connection:
                connection.executescript(SQLITE_SCHEMA)
        except sqlite3.Error as exc:
            raise TaskRepositoryError("database initialization failed") from exc

    def _fetch_all(
        self,
        query: str,
        values: list[Any],
    ) -> list[sqlite3.Row | dict[str, Any]]:
        try:
            with self._managed_connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                return list(cursor.fetchall())
        except (PostgresError, sqlite3.Error) as exc:
            raise TaskRepositoryError("database read failed") from exc

    def _fetch_one(
        self,
        query: str,
        values: list[Any],
        *,
        commit: bool,
    ) -> sqlite3.Row | dict[str, Any] | None:
        try:
            with self._managed_connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                row = cursor.fetchone()
                if commit:
                    connection.commit()
                return row
        except (PostgresError, sqlite3.Error) as exc:
            raise TaskRepositoryError("database read failed") from exc

    def _execute_insert(self, query: str, values: list[Any]) -> int:
        try:
            with self._managed_connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                connection.commit()
                return int(cursor.lastrowid)
        except sqlite3.Error as exc:
            raise TaskRepositoryError("database insert failed") from exc

    def _execute_update(self, query: str, values: list[Any]) -> int:
        try:
            with self._managed_connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                connection.commit()
                return int(cursor.rowcount)
        except (PostgresError, sqlite3.Error) as exc:
            raise TaskRepositoryError("database update failed") from exc

    def _execute_delete(self, query: str, values: list[Any]) -> int:
        try:
            with self._connection() as connection:
                cursor = connection.execute(self._format_query(query), values)
                connection.commit()
                return int(cursor.rowcount)
        except (PostgresError, sqlite3.Error) as exc:
            raise TaskRepositoryError("database delete failed") from exc

    def _execute_field_updates(
        self,
        *,
        owner: OwnerKey,
        task_id: int,
        changes: dict[str, Any],
    ) -> int:
        try:
            with self._managed_connection() as connection:
                updated = 0
                for field_name, value in changes.items():
                    row_count = self._execute_static_field_update(
                        connection,
                        owner,
                        task_id,
                        field_name,
                        value,
                    )
                    updated = max(updated, row_count)
                connection.commit()
                return updated
        except (PostgresError, sqlite3.Error) as exc:
            raise TaskRepositoryError("database update failed") from exc

    def _execute_static_field_update(
        self,
        connection: Any,
        owner: OwnerKey,
        task_id: int,
        field_name: str,
        value: Any,
    ) -> int:
        values = [value, owner.issuer, owner.subject, task_id]
        if field_name == "title":
            cursor = connection.execute(
                self._format_query(
                    "UPDATE task SET title = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?",
                ),
                values,
            )
        elif field_name == "description":
            cursor = connection.execute(
                self._format_query(
                    "UPDATE task SET description = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?",
                ),
                values,
            )
        elif field_name == "due_date":
            values[0] = self._date_to_database(value)
            cursor = connection.execute(
                self._format_query(
                    "UPDATE task SET due_date = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?",
                ),
                values,
            )
        elif field_name == "priority":
            cursor = connection.execute(
                self._format_query(
                    "UPDATE task SET priority = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?",
                ),
                values,
            )
        elif field_name == "status":
            cursor = connection.execute(
                self._format_query(
                    "UPDATE task SET status = ?, "
                    "updated_at = CURRENT_TIMESTAMP "
                    "WHERE owner_issuer = ? AND owner_subject = ? AND id = ?",
                ),
                values,
            )
        else:
            raise TaskRepositoryError("unsupported task field")
        return int(cursor.rowcount)

    def _connection(self) -> Any:
        if self._driver == "postgres":
            return self._postgres_connection()
        return self._sqlite_connection()

    @contextmanager
    def _managed_connection(self) -> Iterator[Any]:
        connection = self._connection()
        try:
            yield connection
        finally:
            connection.close()

    def _sqlite_connection(self) -> sqlite3.Connection:
        parsed = urlparse(self.database_url)
        database_path = parsed.path
        connection = sqlite3.connect(database_path)
        connection.row_factory = sqlite3.Row
        return connection

    def _postgres_connection(self) -> Any:
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise TaskRepositoryError("PostgreSQL driver is unavailable") from exc
        return psycopg.connect(self.database_url, row_factory=dict_row)

    def _format_query(self, query: str) -> str:
        if self._driver == "postgres":
            return query.replace("?", "%s")
        return query

    @staticmethod
    def _date_to_database(value: date | None) -> str | None:
        return value.isoformat() if value is not None else None

    @staticmethod
    def _is_valid_id(task_id: str) -> bool:
        return task_id.isdecimal() and int(task_id) > 0

    @staticmethod
    def _task_from_row(row: sqlite3.Row | dict[str, Any]) -> TaskResponse:
        due_date = row["due_date"]
        if isinstance(due_date, str):
            due_date = date.fromisoformat(due_date)
        return TaskResponse(
            id=str(row["id"]),
            title=row["title"],
            description=row["description"],
            due_date=due_date,
            priority=row["priority"],
            status=row["status"],
        )


try:
    from psycopg import Error as PostgresError
except ImportError:
    PostgresError = sqlite3.Error


__all__ = [
    "OwnerKey",
    "TaskRepository",
    "TaskRepositoryError",
]
