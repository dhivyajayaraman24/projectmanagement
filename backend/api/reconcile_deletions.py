"""Replay deletion markers after restore before staff traffic resumes."""

from __future__ import annotations

from dataclasses import dataclass

from api.deletion_ledger import DeletionLedger
from api.task_repository import TaskRepository, TaskRepositoryError


class RestoreReplayError(Exception):
    """Raised when restore replay cannot prove marked rows are absent."""


@dataclass
class RestoreReplayGate:
    """Fail closed until deletion markers are replayed and verified."""

    repository: TaskRepository
    ledger: DeletionLedger
    restore_in_progress: bool = False
    verified: bool = True

    def begin_restore(self) -> None:
        """Protect markers and block staff traffic during restore."""
        self.restore_in_progress = True
        self.verified = False
        self.ledger.protect_restore_markers(True)

    def replay_and_verify(self) -> None:
        """Idempotently hard-delete every marked task and verify absence."""
        self.verified = False
        for marker in self.ledger.list_markers():
            try:
                self.repository.delete_task(marker.owner, marker.task_id)
                if self.repository.get_task(marker.owner, marker.task_id):
                    raise RestoreReplayError("marked task row remains present")
            except TaskRepositoryError as exc:
                raise RestoreReplayError("restore replay failed") from exc
            self.ledger.mark_verified(marker.owner, marker.task_id)

        self.restore_in_progress = False
        self.verified = True
        self.ledger.protect_restore_markers(False)

    def require_verified(self) -> None:
        """Fail closed while restore replay has not passed verification."""
        if self.restore_in_progress or not self.verified:
            raise RestoreReplayError("restore replay is not verified")


__all__ = [
    "RestoreReplayError",
    "RestoreReplayGate",
]
