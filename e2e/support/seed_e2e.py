#!/usr/bin/env python3
"""Reset and seed the local SQLite stores used by Playwright."""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEED_PATH = ROOT / "fixtures" / "feat-001-private-task-management.seed.json"
TMP_DIR = ROOT / ".tmp"
TASK_DB = TMP_DIR / "tasks.sqlite3"
PREVIEW_DB = TMP_DIR / "preview.sqlite3"
LEDGER_DB = TMP_DIR / "deletion-ledger.sqlite3"

PREVIEW_ISSUER = "buildiq-local-preview"
ITERATIONS = 390_000
SALT_BYTES = 16
KEY_BYTES = 32

ACCOUNTS = {
    "invited_staff_primary": {
        "email": "primary.staff@example.test",
        "password": "primary-password",
        "role": "staff",
    },
    "invited_staff_secondary": {
        "email": "secondary.staff@example.test",
        "password": "secondary-password",
        "role": "staff",
    },
    "new_empty_staff": {
        "email": "empty.staff@example.test",
        "password": "empty-password",
        "role": "staff",
    },
    "preview_seeded_staff": {
        "email": "preview.staff@example.test",
        "password": "preview-password",
        "role": "preview_admin",
    },
}


def main() -> int:
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    for database in (TASK_DB, PREVIEW_DB, LEDGER_DB):
        database.unlink(missing_ok=True)

    seed = json.loads(SEED_PATH.read_text(encoding="utf-8"))
    owner_by_record = seed["metadata"]["record_owners"]
    records = selected_records(seed, sys.argv[1] if len(sys.argv) > 1 else None)

    seed_preview_accounts()
    seed_tasks(records, owner_by_record)
    seed_deletion_ledger()
    return 0


def selected_records(seed: dict[str, object], fac_id: str | None) -> list[dict[str, object]]:
    records = seed["records"]
    if fac_id is None:
        return records

    scenario_ids = set(seed["scenarios"].get(fac_id, []))
    if fac_id in {"FAC-004", "FAC-006"}:
        scenario_ids = set()
    if fac_id == "FAC-007":
        scenario_ids.discard("task-primary-repair-counter-display")

    return [
        record
        for record in records
        if str(record["id"]) in scenario_ids
    ]


def seed_preview_accounts() -> None:
    with sqlite3.connect(PREVIEW_DB) as connection:
        connection.execute(
            """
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
            """,
        )
        for account in ACCOUNTS.values():
            normalized = normalize_email(account["email"])
            connection.execute(
                """
                INSERT INTO preview_account
                  (email, normalized_email, role, subject, password_hash)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    account["email"],
                    normalized,
                    account["role"],
                    stable_subject(normalized),
                    hash_password(account["password"]),
                ),
            )


def seed_tasks(records: list[dict[str, object]], owner_by_record: dict[str, str]) -> None:
    with sqlite3.connect(TASK_DB) as connection:
        connection.executescript(
            """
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
            """,
        )
        for index, record in enumerate(records, start=1):
            owner_key = owner_by_record[str(record["id"])]
            account = ACCOUNTS[owner_key]
            connection.execute(
                """
                INSERT INTO task
                  (id, owner_issuer, owner_subject, title, description, due_date, priority, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    index,
                    PREVIEW_ISSUER,
                    stable_subject(normalize_email(account["email"])),
                    record["title"],
                    record["description"],
                    record["due_date"],
                    record["priority"],
                    record["status"],
                ),
            )


def seed_deletion_ledger() -> None:
    with sqlite3.connect(LEDGER_DB) as connection:
        connection.executescript(
            """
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
            """,
        )


def normalize_email(email: str) -> str:
    return email.strip().casefold()


def stable_subject(normalized_email: str) -> str:
    digest = hashlib.sha256(normalized_email.encode("utf-8")).hexdigest()
    return f"preview:{digest}"


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt,
        ITERATIONS,
        dklen=KEY_BYTES,
    )
    return f"pbkdf2_sha256${ITERATIONS}${encode(salt)}${encode(digest)}"


def encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


if __name__ == "__main__":
    os.chdir(ROOT.parent)
    raise SystemExit(main())
