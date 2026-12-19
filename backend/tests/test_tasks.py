"""Tests for owner-scoped task persistence routes."""

from pathlib import Path
from unittest import TestCase

import pytest
from httpx import ASGITransport, AsyncClient

from api import auth as auth_module
from api import tasks as tasks_module
from api.auth import SESSION_COOKIE
from api.deletion import TaskDeletionService
from api.deletion_ledger import DeletionLedger
from api.main import app
from api.reconcile_deletions import RestoreReplayGate
from api.session_store import SessionRecord, SessionStore
from api.task_repository import OwnerKey, TaskRepository, TaskRepositoryError


@pytest.fixture(name="task_repository")
def task_repository_fixture(tmp_path: Path) -> TaskRepository:
    """Provide isolated SQLite persistence for task route tests."""
    database_url = f"sqlite:///{tmp_path / 'tasks.sqlite3'}"
    return TaskRepository(database_url=database_url)


@pytest.fixture(name="deletion_ledger")
def deletion_ledger_fixture(tmp_path: Path) -> DeletionLedger:
    """Provide isolated durable deletion state for task route tests."""
    ledger_url = f"sqlite:///{tmp_path / 'deletion_ledger.sqlite3'}"
    return DeletionLedger(ledger_url=ledger_url)


@pytest.fixture(name="session_store")
def session_store_fixture() -> SessionStore:
    """Provide an overrideable session store for route tests."""
    store = SessionStore()
    app.dependency_overrides[auth_module.get_session_store] = lambda: store
    return store


@pytest.fixture(name="session")
def session_fixture(session_store: SessionStore) -> SessionRecord:
    """Create a verified owner session for protected route tests."""
    return session_store.create_session(
        issuer="https://provider.example",
        subject="owner-subject",
        display_name="Task Owner",
        token_material={},
    )


@pytest.fixture(autouse=True)
def override_repository(
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Route task requests to the isolated repository."""
    app.dependency_overrides[tasks_module.get_task_repository] = (
        lambda: task_repository
    )
    app.dependency_overrides[tasks_module.get_deletion_ledger] = (
        lambda: deletion_ledger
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
# task_id=TASK-008 ac_id=AC-019 verifies account isolation for list and writes.
@pytest.mark.asyncio
async def test_two_accounts_are_isolated_for_lists_mutations_and_ids(
    session: SessionRecord,
    session_store: SessionStore,
    task_repository: TaskRepository,
) -> None:
    """Two owners cannot see, mutate or infer each other's task IDs."""
    checks = TestCase()
    other_session = session_store.create_session(
        issuer=session.issuer,
        subject="other-owner",
        display_name="Other Owner",
        token_material={},
    )
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        owner_create = await client.post(
            "/api/v1/tasks",
            json={"title": "Owner private task"},
            headers=_write_headers(session),
        )
        owner_id = owner_create.json()["id"]

        client.cookies.set(SESSION_COOKIE, other_session.session_id)
        other_create = await client.post(
            "/api/v1/tasks",
            json={"title": "Other private task"},
            headers=_write_headers(other_session),
        )
        foreign_patch = await client.patch(
            f"/api/v1/tasks/{owner_id}",
            json={"status": "Completed"},
            headers=_write_headers(other_session),
        )
        foreign_delete = await client.delete(
            f"/api/v1/tasks/{owner_id}",
            headers=_write_headers(other_session),
        )
        other_list = await client.get("/api/v1/tasks")

        client.cookies.set(SESSION_COOKIE, session.session_id)
        owner_list = await client.get("/api/v1/tasks")

    owner = OwnerKey(issuer=session.issuer, subject=session.subject)
    checks.assertEqual(foreign_patch.status_code, 404)
    checks.assertEqual(foreign_delete.status_code, 404)
    checks.assertEqual(foreign_delete.json(), {
        "detail": "Not Found",
        "action": "refresh_tasks",
    })
    checks.assertEqual(other_list.json(), [other_create.json()])
    checks.assertEqual(owner_list.json(), [owner_create.json()])
    checks.assertEqual(
        task_repository.get_task(owner, owner_id).status,
        "Pending",
    )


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


# feature_id=REQ-004 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-004 ac_id=AC-009 verifies 204 follows committed deletion
# and deleted tasks stay absent from fresh repository reads.
@pytest.mark.asyncio
async def test_confirmed_delete_returns_204_after_commit_and_stays_absent(
    session: SessionRecord,
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Confirmed delete removes the task from list and reload views."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        first_response = await client.post(
            "/api/v1/tasks",
            json={"title": "Remove old task"},
            headers=_write_headers(session),
        )
        second_response = await client.post(
            "/api/v1/tasks",
            json={"title": "Keep current task"},
            headers=_write_headers(session),
        )
        deleted_id = first_response.json()["id"]

        delete_response = await client.delete(
            f"/api/v1/tasks/{deleted_id}",
            headers=_write_headers(session),
        )
        list_response = await client.get("/api/v1/tasks")

    reloaded_repository = TaskRepository(
        database_url=task_repository.database_url,
    )
    owner = OwnerKey(
        issuer=session.issuer,
        subject=session.subject,
    )

    checks.assertEqual(delete_response.status_code, 204)
    checks.assertEqual(delete_response.content, b"")
    checks.assertEqual(list_response.status_code, 200)
    checks.assertEqual(list_response.json(), [second_response.json()])
    checks.assertIsNone(reloaded_repository.get_task(owner, deleted_id))
    checks.assertTrue(deletion_ledger.has_marker(owner, deleted_id))


# feature_id=REQ-010 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-004 ac_id=AC-010 verifies uncertain delete outcomes return
# sanitized reconciliation failure instead of success.
@pytest.mark.asyncio
async def test_uncertain_delete_returns_sanitized_reconciliation_failure(
    session: SessionRecord,
    task_repository: TaskRepository,
) -> None:
    """Uncertain delete does not report 204 or disclose task content."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    def fail_delete(_owner: OwnerKey, _task_id: str) -> bool:
        raise TaskRepositoryError("simulated delete uncertainty")

    task_repository.delete_task = fail_delete

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        create_response = await client.post(
            "/api/v1/tasks",
            json={"title": "Sensitive task title"},
            headers=_write_headers(session),
        )
        task_id = create_response.json()["id"]

        delete_response = await client.delete(
            f"/api/v1/tasks/{task_id}",
            headers=_write_headers(session),
        )

    checks.assertEqual(delete_response.status_code, 503)
    checks.assertEqual(delete_response.json()["detail"], (
        "Deletion outcome uncertain"
    ))
    checks.assertEqual(delete_response.json()["action"], "refresh_tasks")
    checks.assertNotIn("Sensitive task title", delete_response.text)


# feature_id=REQ-004 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-004 ac_id=AC-010 verifies retry completes marked absent rows.
def test_delete_retry_completes_interrupted_absent_marked_task(
    session: SessionRecord,
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """A retry reconciles a durable intent when the row is already absent."""
    checks = TestCase()
    owner = OwnerKey(
        issuer=session.issuer,
        subject=session.subject,
    )
    task = task_repository.create_task(
        owner=owner,
        title="Interrupted delete",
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

    markers = deletion_ledger.list_markers()
    checks.assertEqual(len(markers), 1)
    checks.assertEqual(markers[0].task_id, task.id)
    checks.assertEqual(markers[0].state, "completed")
    checks.assertIsNone(task_repository.get_task(owner, task.id))


# feature_id=REQ-010 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-004 ac_id=AC-010 verifies task traffic fails closed during restore.
@pytest.mark.asyncio
async def test_task_routes_fail_closed_until_restore_replay_verified(
    session: SessionRecord,
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Task routes reject traffic while restore replay is unverified."""
    checks = TestCase()
    transport = ASGITransport(app=app)
    gate = RestoreReplayGate(
        repository=task_repository,
        ledger=deletion_ledger,
        restore_in_progress=True,
        verified=False,
    )
    app.dependency_overrides[tasks_module.get_restore_replay_gate] = (
        lambda: gate
    )

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        response = await client.get("/api/v1/tasks")

    checks.assertEqual(response.status_code, 503)
    checks.assertEqual(response.json(), {
        "detail": "Restore replay is not verified",
    })


def test_restore_replay_removes_marked_rows_before_reopening_traffic(
    task_repository: TaskRepository,
    deletion_ledger: DeletionLedger,
) -> None:
    """Restore replay deletes marked rows and then reopens the gate."""
    checks = TestCase()
    owner = OwnerKey(
        issuer="https://provider.example",
        subject="owner-subject",
    )
    task = task_repository.create_task(
        owner=owner,
        title="Restored deleted task",
        description=None,
        due_date=None,
        priority="High",
    )
    deletion_ledger.record_intent(owner, task.id)
    gate = RestoreReplayGate(
        repository=task_repository,
        ledger=deletion_ledger,
    )

    gate.begin_restore()
    gate.replay_and_verify()

    checks.assertIsNone(task_repository.get_task(owner, task.id))
    checks.assertFalse(gate.restore_in_progress)
    checks.assertTrue(gate.verified)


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


# feature_id=REQ-003 run_id=781dcfb139e6420abb9b0587b7b122b0
# task_id=TASK-008 ac_id=AC-019 verifies title/date/status API contracts.
@pytest.mark.asyncio
async def test_task_contract_rejects_invalid_dates_and_extra_fields(
    session: SessionRecord,
) -> None:
    """Task API rejects invalid date, status and extra-field shapes."""
    checks = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="https://testserver",
    ) as client:
        client.cookies.set(SESSION_COOKIE, session.session_id)
        invalid_date = await client.post(
            "/api/v1/tasks",
            json={"title": "Bad date", "due_date": "2027-13-40"},
            headers=_write_headers(session),
        )
        extra_field = await client.post(
            "/api/v1/tasks",
            json={"title": "Extra", "owner_subject": "leak"},
            headers=_write_headers(session),
        )
        created = await client.post(
            "/api/v1/tasks",
            json={"title": "Valid"},
            headers=_write_headers(session),
        )
        invalid_status = await client.patch(
            f"/api/v1/tasks/{created.json()['id']}",
            json={"status": "Archived"},
            headers=_write_headers(session),
        )

    checks.assertEqual(invalid_date.status_code, 422)
    checks.assertEqual(extra_field.status_code, 422)
    checks.assertEqual(invalid_status.status_code, 422)


def test_repository_requires_database_url_for_staging_or_production(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Staging and production do not silently fall back to SQLite."""
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setenv("APP_ENV", "staging")

    with pytest.raises(TaskRepositoryError):
        TaskRepository()
