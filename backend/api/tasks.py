"""Authenticated task routes."""

from __future__ import annotations

from functools import partial
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from api.auth import get_session_store, no_store, require_session
from api.deletion import (
    DeletionNotFoundError,
    DeletionOutcomeUncertainError,
    DeletionStateUnavailableError,
    TaskDeletionService,
)
from api.deletion_ledger import DeletionLedger
from api.reconcile_deletions import RestoreReplayError, RestoreReplayGate
from api.session_store import SessionRecord, SessionStore
from api.task_models import (
    TaskCreateRequest,
    TaskPatchRequest,
    TaskResponse,
)
from api.task_repository import (
    OwnerKey,
    TaskRepository,
    TaskRepositoryError,
)

_repository: TaskRepository | None = None
_deletion_ledger: DeletionLedger | None = None
_restore_replay_gate: RestoreReplayGate | None = None


def get_task_repository() -> TaskRepository:
    """Return the configured task repository."""
    global _repository
    if _repository is None:
        _repository = TaskRepository()
    return _repository


def get_deletion_ledger() -> DeletionLedger:
    """Return the configured durable deletion ledger."""
    global _deletion_ledger
    if _deletion_ledger is None:
        _deletion_ledger = DeletionLedger()
    return _deletion_ledger


SessionStoreDependency = Annotated[SessionStore, Depends(get_session_store)]


def verified_session(
    request: Request,
    session_store: SessionStoreDependency,
) -> SessionRecord:
    """Require a live server-side session for task access."""
    return require_session(request, session_store)


SessionDependency = Annotated[SessionRecord, Depends(verified_session)]
RepositoryDependency = Annotated[TaskRepository, Depends(get_task_repository)]
LedgerDependency = Annotated[DeletionLedger, Depends(get_deletion_ledger)]


def get_restore_replay_gate(
    repository: RepositoryDependency,
    ledger: LedgerDependency,
) -> RestoreReplayGate:
    """Return the restore replay gate for task traffic."""
    global _restore_replay_gate
    if (
        _restore_replay_gate is None
        or _restore_replay_gate.repository is not repository
        or _restore_replay_gate.ledger is not ledger
    ):
        _restore_replay_gate = RestoreReplayGate(
            repository=repository,
            ledger=ledger,
        )
    return _restore_replay_gate


RestoreGateDependency = Annotated[
    RestoreReplayGate,
    Depends(get_restore_replay_gate),
]


def require_restore_replay_verified(gate: RestoreGateDependency) -> None:
    """Block task routes until restore replay verification has passed."""
    try:
        gate.require_verified()
    except RestoreReplayError:
        raise HTTPException(
            status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            detail="Restore replay is not verified",
        ) from None


router = APIRouter(
    prefix="/api/v1/tasks",
    tags=["tasks"],
    dependencies=[Depends(require_restore_replay_verified)],
)


@router.get("", response_model=list[TaskResponse])
async def list_tasks(
    session: SessionDependency,
    repository: RepositoryDependency,
) -> JSONResponse:
    """List every task owned by the authenticated session."""
    try:
        tasks = await run_in_threadpool(
            repository.list_tasks,
            _owner_from_session(session),
        )
    except TaskRepositoryError:
        raise _service_unavailable() from None
    return no_store(
        JSONResponse([task.model_dump(mode="json") for task in tasks]),
    )


@router.post(
    "",
    response_model=TaskResponse,
    status_code=HTTPStatus.CREATED,
)
async def create_task(
    payload: TaskCreateRequest,
    request: Request,
    session: SessionDependency,
    repository: RepositoryDependency,
) -> JSONResponse:
    """Create a Pending task for the authenticated owner."""
    _require_valid_write(request, session)
    try:
        task = await run_in_threadpool(
            partial(
                repository.create_task,
                owner=_owner_from_session(session),
                title=payload.title,
                description=payload.description,
                due_date=payload.due_date,
                priority=payload.priority,
            ),
        )
    except TaskRepositoryError:
        raise _service_unavailable() from None
    return no_store(
        JSONResponse(
            task.model_dump(mode="json"),
            status_code=HTTPStatus.CREATED,
        ),
    )


@router.patch("/{task_id}", response_model=TaskResponse)
async def update_task(
    task_id: str,
    payload: TaskPatchRequest,
    request: Request,
    session: SessionDependency,
    repository: RepositoryDependency,
) -> JSONResponse:
    """Update allowed task fields for the authenticated owner."""
    _require_valid_write(request, session)
    changes = _payload_changes(payload)
    try:
        task = await run_in_threadpool(
            partial(
                repository.update_task,
                owner=_owner_from_session(session),
                task_id=task_id,
                changes=changes,
            ),
        )
    except TaskRepositoryError:
        raise _service_unavailable() from None
    if task is None:
        raise HTTPException(status_code=HTTPStatus.NOT_FOUND)
    return no_store(JSONResponse(task.model_dump(mode="json")))


@router.delete(
    "/{task_id}",
    status_code=HTTPStatus.NO_CONTENT,
    response_class=Response,
)
async def delete_task(
    task_id: str,
    request: Request,
    session: SessionDependency,
    repository: RepositoryDependency,
    ledger: LedgerDependency,
) -> Response:
    """Delete an owned task after confirmation and durable intent."""
    _require_valid_write(request, session)
    service = TaskDeletionService(repository=repository, ledger=ledger)
    try:
        await run_in_threadpool(
            service.delete_confirmed,
            _owner_from_session(session),
            task_id,
        )
    except DeletionNotFoundError:
        return no_store(
            JSONResponse(
                {
                    "detail": "Not Found",
                    "action": "refresh_tasks",
                },
                status_code=HTTPStatus.NOT_FOUND,
            ),
        )
    except DeletionStateUnavailableError:
        raise HTTPException(
            status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
            detail="Deletion state unavailable",
        ) from None
    except DeletionOutcomeUncertainError:
        return no_store(
            JSONResponse(
                {
                    "detail": "Deletion outcome uncertain",
                    "action": "refresh_tasks",
                },
                status_code=HTTPStatus.SERVICE_UNAVAILABLE,
            ),
        )
    except TaskRepositoryError:
        raise _service_unavailable() from None

    return no_store(Response(status_code=HTTPStatus.NO_CONTENT))


def _owner_from_session(session: SessionRecord) -> OwnerKey:
    return OwnerKey(issuer=session.issuer, subject=session.subject)


def _payload_changes(payload: TaskPatchRequest) -> dict[str, Any]:
    return payload.model_dump(exclude_unset=True)


def _require_valid_write(request: Request, session: SessionRecord) -> None:
    if not _is_same_origin(request):
        raise HTTPException(status_code=HTTPStatus.FORBIDDEN)
    if request.headers.get("x-csrf-proof") != session.csrf_proof:
        raise HTTPException(status_code=HTTPStatus.FORBIDDEN)


def _is_same_origin(request: Request) -> bool:
    expected = f"{request.url.scheme}://{request.url.netloc}"
    origin = request.headers.get("origin")
    if origin:
        return origin == expected
    referer = request.headers.get("referer")
    if referer:
        return referer.startswith(f"{expected}/")
    return False


def _service_unavailable() -> HTTPException:
    return HTTPException(
        status_code=HTTPStatus.INTERNAL_SERVER_ERROR,
        detail="Task service unavailable",
    )


__all__ = [
    "get_deletion_ledger",
    "get_restore_replay_gate",
    "get_task_repository",
    "require_restore_replay_verified",
    "router",
    "verified_session",
]
