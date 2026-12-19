"""Authenticated task routes."""

from __future__ import annotations

from functools import partial
from http import HTTPStatus
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from api.auth import no_store, require_session
from api.session_store import SessionRecord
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

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])
_repository: TaskRepository | None = None


def get_task_repository() -> TaskRepository:
    """Return the configured task repository."""
    global _repository
    if _repository is None:
        _repository = TaskRepository()
    return _repository


def verified_session(request: Request) -> SessionRecord:
    """Require a live server-side session for task access."""
    return require_session(request)


SessionDependency = Annotated[SessionRecord, Depends(verified_session)]
RepositoryDependency = Annotated[TaskRepository, Depends(get_task_repository)]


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
    "get_task_repository",
    "router",
    "verified_session",
]
