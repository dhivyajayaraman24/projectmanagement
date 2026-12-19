"""Tests for deletion recovery controls and failure mapping."""

from pathlib import Path
from unittest import TestCase

import pytest

from api.deletion import (
    BACKUP_RETENTION_LIMIT_DAYS,
    RECOVERY_DECLARATION_LIMIT_HOURS,
    DeletionNotFoundError,
    DeletionOutcomeUncertainError,
    DeletionStateUnavailableError,
    TaskDeletionService,
    deletion_failure_category,
)
from api.deletion_ledger import DeletionLedger, DeletionLedgerError
from api.task_repository import OwnerKey, TaskRepository


@pytest.fixture(name="task_repository")
def task_repository_fixture(tmp_path: Path) -> TaskRepository:
    """Provide isolated SQLite persistence for deletion tests."""
    return TaskRepository(database_url=f"sqlite:///{tmp_path / 'tasks.sqlite3'}")


@pytest.fixture(name="deletion_ledger")
def deletion_ledger_fixture(tmp_path: Path) -> DeletionLedger:
    """Provide isolated deletion ledger persistence for deletion tests."""
    return DeletionLedger(
        ledger_url=f"sqlite:///{tmp_path / 'deletion_ledger.sqlite3'}",
    )


def owner_key(subject: str = "owner-subject") -> OwnerKey:
    """Return a stable synthetic owner key."""
    return OwnerKey(
        issuer="https://provider.example",
        subject=subject,
    )


# feature_id=REQ-010 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies interrupted delete replay behavior.
def test_interrupted_delete_replay_keeps_deleted_task_absent(
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Replay completes an intent when the live row is already absent."""
    checks = TestCase()
    owner = owner_key()
    task = task_repository.create_task(
        owner=owner,
        title="Replay deletion",
        description=None,
        due_date=None,
        priority="Medium",
    )
    deletion_ledger.record_intent(owner, task.id)
    checks.assertTrue(task_repository.delete_task(owner, task.id))

    service = TaskDeletionService(
        repository=task_repository,
        ledger=deletion_ledger,
    )
    service.delete_confirmed(owner, task.id)

    checks.assertIsNone(task_repository.get_task(owner, task.id))
    checks.assertEqual(deletion_ledger.list_markers()[0].state, "completed")


# feature_id=REQ-004 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies missing and foreign IDs match.
def test_missing_and_foreign_ids_share_not_found_deletion_result(
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Missing, invalid and foreign IDs are indistinguishable to callers."""
    owner = owner_key()
    foreign_owner = owner_key("foreign-subject")
    task = task_repository.create_task(
        owner=owner,
        title="Private task",
        description=None,
        due_date=None,
        priority="High",
    )
    service = TaskDeletionService(
        repository=task_repository,
        ledger=deletion_ledger,
    )

    with pytest.raises(DeletionNotFoundError):
        service.delete_confirmed(foreign_owner, task.id)
    with pytest.raises(DeletionNotFoundError):
        service.delete_confirmed(owner, "999")
    with pytest.raises(DeletionNotFoundError):
        service.delete_confirmed(owner, "not-a-number")


class FailingIntentLedger:
    """Ledger stand-in that fails before live rows are deleted."""

    def record_intent(self, _owner: OwnerKey, _task_id: str) -> None:
        """Simulate unavailable durable ledger writes."""
        raise DeletionLedgerError("unavailable")

    def has_marker(self, _owner: OwnerKey, _task_id: str) -> bool:
        """No marker can be trusted after the simulated failure."""
        return False

    def mark_completed(self, _owner: OwnerKey, _task_id: str) -> None:
        """Completion is unreachable when intent fails first."""


# feature_id=REQ-010 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies ledger failures fail before deletion.
def test_ledger_failure_does_not_delete_live_task(
    task_repository: TaskRepository,
) -> None:
    """Durable intent failure stops deletion before live data changes."""
    checks = TestCase()
    owner = owner_key()
    task = task_repository.create_task(
        owner=owner,
        title="Keep without ledger",
        description=None,
        due_date=None,
        priority="Medium",
    )
    service = TaskDeletionService(
        repository=task_repository,
        ledger=FailingIntentLedger(),
    )

    with pytest.raises(DeletionStateUnavailableError) as exc_info:
        service.delete_confirmed(owner, task.id)

    checks.assertEqual(
        deletion_failure_category(exc_info.value),
        "ledger_failure",
    )
    checks.assertEqual(
        task_repository.get_task(owner, task.id).title,
        "Keep without ledger",
    )


# feature_id=REQ-010 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies recovery limits are explicit.
def test_recovery_control_limits_are_explicit() -> None:
    """Operational recovery boundaries are implemented as named controls."""
    checks = TestCase()

    checks.assertEqual(BACKUP_RETENTION_LIMIT_DAYS, 7)
    checks.assertEqual(RECOVERY_DECLARATION_LIMIT_HOURS, 24)
    checks.assertEqual(
        deletion_failure_category(DeletionOutcomeUncertainError()),
        "reconciliation_failure",
    )
