"""Confirmed task deletion protocol."""

from __future__ import annotations

from dataclasses import dataclass

from api.deletion_ledger import DeletionLedger, DeletionLedgerError
from api.task_repository import OwnerKey, TaskRepository, TaskRepositoryError

BACKUP_RETENTION_LIMIT_DAYS = 7
RECOVERY_DECLARATION_LIMIT_HOURS = 24


class DeletionNotFoundError(Exception):
    """Raised for missing, invalid or foreign task IDs."""


class DeletionOutcomeUncertainError(Exception):
    """Raised when a delete was started but the result is not provable."""


class DeletionStateUnavailableError(Exception):
    """Raised when durable intent cannot be recorded before deletion."""


def deletion_failure_category(error: Exception) -> str:
    """Classify deletion failures for operational routing only."""
    if isinstance(error, DeletionStateUnavailableError):
        return "ledger_failure"
    if isinstance(error, DeletionOutcomeUncertainError):
        return "reconciliation_failure"
    if isinstance(error, DeletionNotFoundError):
        return "not_found"
    return "api_error"


@dataclass(frozen=True)
class TaskDeletionService:
    """Coordinate ledger intent with owner-scoped hard deletion."""

    repository: TaskRepository
    ledger: DeletionLedger

    def delete_confirmed(self, owner: OwnerKey, task_id: str) -> None:
        """Delete an owned task and return only after commit is verified."""
        task = self.repository.get_task(owner, task_id)
        if task is None:
            self._complete_absent_marked_deletion(owner, task_id)
            return

        try:
            self.ledger.record_intent(owner, task_id)
            if not self.ledger.has_marker(owner, task_id):
                raise DeletionLedgerError("deletion intent was not confirmed")
        except DeletionLedgerError as exc:
            raise DeletionStateUnavailableError from exc

        try:
            deleted = self.repository.delete_task(owner, task_id)
        except TaskRepositoryError as exc:
            raise DeletionOutcomeUncertainError from exc

        if not deleted:
            try:
                task_remains = self.repository.get_task(owner, task_id)
            except TaskRepositoryError as exc:
                raise DeletionOutcomeUncertainError from exc
            if task_remains is not None:
                raise DeletionOutcomeUncertainError

        try:
            self.ledger.mark_completed(owner, task_id)
        except DeletionLedgerError as exc:
            raise DeletionOutcomeUncertainError from exc

    def _complete_absent_marked_deletion(
        self,
        owner: OwnerKey,
        task_id: str,
    ) -> None:
        """Finish an interrupted deletion when durable intent exists."""
        try:
            marker_exists = self.ledger.has_marker(owner, task_id)
        except DeletionLedgerError as exc:
            raise DeletionStateUnavailableError from exc

        if not marker_exists:
            raise DeletionNotFoundError

        try:
            if self.repository.get_task(owner, task_id) is not None:
                raise DeletionOutcomeUncertainError
        except TaskRepositoryError as exc:
            raise DeletionOutcomeUncertainError from exc

        try:
            self.ledger.mark_completed(owner, task_id)
        except DeletionLedgerError as exc:
            raise DeletionOutcomeUncertainError from exc


__all__ = [
    "BACKUP_RETENTION_LIMIT_DAYS",
    "RECOVERY_DECLARATION_LIMIT_HOURS",
    "DeletionNotFoundError",
    "DeletionOutcomeUncertainError",
    "DeletionStateUnavailableError",
    "TaskDeletionService",
    "deletion_failure_category",
]
