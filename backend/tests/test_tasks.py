"""Tests for owner-scoped task persistence routes."""

from pathlib import Path
from unittest import TestCase

import pytest
from httpx import ASGITransport, AsyncClient

from api import auth as auth_module
from api import tasks as tasks_module
from api.auth import SESSION_COOKIE
from api.main import app
from api.session_store import SessionRecord, SessionStore
from api.task_repository import OwnerKey, TaskRepository, TaskRepositoryError


@pytest.fixture(name="task_repository")
def task_repository_fixture(tmp_path: Path) -> TaskRepository:
    """Provide isolated SQLite persistence for task route tests."""
    database_url = f"sqlite:///{tmp_path / 'tasks.sqlite3'}"
    return TaskRepository(database_url=database_url)


@pytest.fixture(name="session")
def session_fixture(monkeypatch: pytest.MonkeyPatch) -> SessionRecord:
    """Create a verified owner session for protected route tests."""
    store = SessionStore()
    monkeypatch.setattr(auth_module, "store", store)
    return store.create_session(
        issuer="https://provider.example",
        subject="owner-subject",
        display_name="Task Owner",
        token_material={},
    )


@pytest.fixture(autouse=True)
def override_repository(task_repository: TaskRepository) -> None:
    """Route task requests to the isolated repository."""
    app.dependency_overrides[tasks_module.get_task_repository] = (
        lambda: task_repository
    )
    yield
    app.dependency_overrides.clear()


def _write_headers(session: SessionRecord) -> dict[str, str]:
    return {
        "origin": "https://testserver",
        "x-csrf-proof": session.csrf_proof,
    }


@pytest.mark.asyncio
async def test_task_routes_require_session_for_private_list() -> None:
    """Private task lists reject callers without a verified session."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        response = await client.get("/api/v1/tasks")

    checks.assertEqual(response.status_code, 401)
    checks.assertEqual(response.json(), {"detail": "Authentication required"})


@pytest.mark.asyncio
async def test_task_writes_require_same_origin_and_csrf(
    session: SessionRecord,
) -> None:
    """Mutations reject cross-site or missing-CSRF write attempts."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        cross_site_response = await client.post(
            "/api/v1/tasks",
            json={"title": "Send report"},
            headers={
                "origin": "https://attacker.example",
                "x-csrf-proof": session.csrf_proof,
            },
        )
        missing_csrf_response = await client.post(
            "/api/v1/tasks",
            json={"title": "Send report"},
            headers={"origin": "https://testserver"},
        )

    checks.assertEqual(cross_site_response.status_code, 403)
    checks.assertEqual(missing_csrf_response.status_code, 403)


# feature_id=REQ-002 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-003 ac_id=AC-007 verifies title-only POST defaults and lists.
@pytest.mark.asyncio
async def test_title_only_post_returns_committed_defaults_and_lists(
    session: SessionRecord,
) -> None:
    """A title-only create returns Pending/Medium and appears in the list."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        create_response = await client.post(
            "/api/v1/tasks",
            json={"title": "  Send report  "},
            headers=_write_headers(session),
        )
        list_response = await client.get("/api/v1/tasks")

    created = create_response.json()
    checks.assertEqual(create_response.status_code, 201)
    checks.assertTrue(created["id"])
    checks.assertEqual(created["title"], "Send report")
    checks.assertIsNone(created["description"])
    checks.assertIsNone(created["due_date"])
    checks.assertEqual(created["priority"], "Medium")
    checks.assertEqual(created["status"], "Pending")
    checks.assertEqual(list_response.status_code, 200)
    checks.assertEqual(list_response.json(), [created])


# feature_id=REQ-003 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-003 ac_id=AC-008 verifies patch updates and blank rejection.
@pytest.mark.asyncio
async def test_patch_clears_fields_sets_status_and_rejects_blank_title(
    session: SessionRecord,
) -> None:
    """Patch clears optional fields, sets status and preserves on 422."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        create_response = await client.post(
            "/api/v1/tasks",
            json={
                "title": "Draft agenda",
                "description": "Planning notes",
                "due_date": "2027-01-15",
                "priority": "High",
            },
            headers=_write_headers(session),
        )
        task_id = create_response.json()["id"]

        complete_response = await client.patch(
            f"/api/v1/tasks/{task_id}",
            json={
                "title": "Final agenda",
                "description": None,
                "due_date": None,
                "priority": "Low",
                "status": "Completed",
            },
            headers=_write_headers(session),
        )
        pending_response = await client.patch(
            f"/api/v1/tasks/{task_id}",
            json={"status": "Pending"},
            headers=_write_headers(session),
        )
        blank_response = await client.patch(
            f"/api/v1/tasks/{task_id}",
            json={"title": "   "},
            headers=_write_headers(session),
        )
        saved_response = await client.get("/api/v1/tasks")

    completed = complete_response.json()
    pending = pending_response.json()
    checks.assertEqual(complete_response.status_code, 200)
    checks.assertEqual(completed["title"], "Final agenda")
    checks.assertIsNone(completed["description"])
    checks.assertIsNone(completed["due_date"])
    checks.assertEqual(completed["priority"], "Low")
    checks.assertEqual(completed["status"], "Completed")
    checks.assertEqual(pending_response.status_code, 200)
    checks.assertEqual(pending["status"], "Pending")
    checks.assertEqual(blank_response.status_code, 422)
    checks.assertEqual(saved_response.json(), [pending])


def test_repository_hides_foreign_missing_and_invalid_task_ids(
    task_repository: TaskRepository,
) -> None:
    """Owner-scoped repository lookups conceal foreign or invalid IDs."""
    checks = TestCase()
    owner = OwnerKey(
        issuer="https://provider.example",
        subject="owner-subject",
    )
    other_owner = OwnerKey(
        issuer="https://provider.example",
        subject="other-subject",
    )

    task = task_repository.create_task(
        owner=owner,
        title="Owner task",
        description=None,
        due_date=None,
        priority="Medium",
    )

    checks.assertIsNone(task_repository.get_task(other_owner, task.id))
    checks.assertIsNone(task_repository.update_task(
        owner=other_owner,
        task_id=task.id,
        changes={"status": "Completed"},
    ))
    checks.assertIsNone(task_repository.get_task(owner, "not-a-number"))
    checks.assertIsNone(task_repository.update_task(
        owner=owner,
        task_id="0",
        changes={"status": "Completed"},
    ))
    checks.assertEqual(task_repository.update_task(
        owner=owner,
        task_id=task.id,
        changes={},
    ), task)


def test_repository_requires_database_url_for_staging_or_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Staging and production do not silently fall back to SQLite."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "staging")

    with pytest.raises(TaskRepositoryError):
        TaskRepository()
