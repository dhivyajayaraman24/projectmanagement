"""Tests for the BuildIQ preview health endpoint."""

from unittest import TestCase

import pytest
from httpx import ASGITransport, AsyncClient

from api.main import app


# feature_id=FEAT-000 run_id=4a7df2c6e05548c591230722f01b26f2
# task_id=TASK-001 ac_id=AC-001 verifies /api/health returns status ok.
@pytest.mark.asyncio
async def test_health_check_returns_ok() -> None:
    """The preview health endpoint returns a minimal success payload."""
    case = TestCase()
    transport = ASGITransport(app=app)

    async with AsyncClient(
        transport=transport,
        base_url="http://testserver",
    ) as client:
        response = await client.get("/api/health")

    case.assertEqual(response.status_code, 200)
    case.assertEqual(response.json(), {"status": "ok"})
