"""FastAPI application for the BuildIQ preview scaffold."""

import json
import logging
import os
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.auth import MissingSessionError, no_store
from api.auth import router as auth_router
from api.preview_auth import router as preview_router
from api.tasks import router as tasks_router


class HealthResponse(BaseModel):
    """Health check response body."""

    status: str


def _docs_enabled() -> bool:
    value = os.getenv("BUILDIQ_ENABLE_DOCS", "")
    return value.lower() in {"1", "true", "yes", "on"}


DOCS_ENABLED = _docs_enabled()
OPERATIONAL_LOGGER = "buildiq.operational"

app = FastAPI(
    title="To-Do List Tracker API",
    docs_url="/docs" if DOCS_ENABLED else None,
    redoc_url="/redoc" if DOCS_ENABLED else None,
    openapi_url="/openapi.json" if DOCS_ENABLED else None,
)
app.include_router(auth_router)
app.include_router(preview_router)
app.include_router(tasks_router)

DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"


@app.middleware("http")
async def operational_metrics_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    """Log route-template metrics without task or user labels."""
    started_at = time.perf_counter()
    correlation_id = (
        request.headers.get("x-correlation-id") or uuid4().hex
    )[:128]
    try:
        response = await call_next(request)
    except Exception:
        duration_ms = round((time.perf_counter() - started_at) * 1000, 3)
        route_template = _metric_route_template(request)
        record_operational_metric(
            route_template=route_template,
            category=_route_category(
                route_template,
                HTTP_STATUS_INTERNAL_ERROR,
            ),
            duration_ms=duration_ms,
            correlation_id=correlation_id,
            status_code=HTTP_STATUS_INTERNAL_ERROR,
        )
        raise
    duration_ms = round((time.perf_counter() - started_at) * 1000, 3)
    route_template = _metric_route_template(request)
    record_operational_metric(
        route_template=route_template,
        category=_route_category(str(route_template), response.status_code),
        duration_ms=duration_ms,
        correlation_id=correlation_id,
        status_code=response.status_code,
    )
    response.headers["x-correlation-id"] = correlation_id
    return response


HTTP_STATUS_INTERNAL_ERROR = 500


def _metric_route_template(request: Request) -> str:
    route = request.scope.get("route")
    return str(getattr(route, "path", request.url.path))


@app.exception_handler(MissingSessionError)
async def missing_session_handler(
    request: object,
    exc: MissingSessionError,
) -> Response:
    """Return a sanitized unauthorized response for task routes."""
    return no_store(
        JSONResponse({"detail": "Authentication required"}, status_code=401),
    )


@app.get(
    "/api/health",
    response_model=HealthResponse,
    summary="Preview health check",
)
async def health_check() -> HealthResponse:
    """Return a minimal preview health status."""
    return HealthResponse(status="ok")


def record_operational_metric(
    *,
    route_template: str,
    category: str,
    duration_ms: float,
    correlation_id: str,
    status_code: int,
) -> None:
    """Emit no-label operational metrics for routing, latency and errors."""
    event = {
        "route_template": route_template,
        "category": category,
        "duration_ms": duration_ms,
        "correlation_id": correlation_id,
        "status_code": status_code,
    }
    logging.getLogger(OPERATIONAL_LOGGER).info(
        json.dumps(event, sort_keys=True),
    )


def _route_category(route_template: str, status_code: int) -> str:
    if route_template == "/api/health":
        return "health"
    if status_code >= 500:
        return "error_volume"
    if route_template.startswith("/api/"):
        return "api"
    if route_template.startswith("/auth/"):
        return "auth"
    return "app"


if ASSETS_DIR.exists():
    app.mount(
        "/assets",
        StaticFiles(directory=ASSETS_DIR),
        name="assets",
    )


def _serve_shell() -> Response:
    """Serve the app shell without embedding task data."""
    if INDEX_FILE.exists():
        return FileResponse(INDEX_FILE)
    return HTMLResponse(
        "<!doctype html><html><head><title>To-Do List Tracker</title>"
        "</head><body><div id=\"root\">To-Do List Tracker</div></body>"
        "</html>",
    )


@app.get("/", include_in_schema=False)
async def serve_index() -> Response:
    """Serve the built React application from the API origin."""
    return _serve_shell()


@app.get("/dashboard", include_in_schema=False)
async def serve_dashboard() -> Response:
    """Serve the session-aware React shell without embedded task data."""
    return _serve_shell()


@app.get("/{path:path}", include_in_schema=False)
async def serve_spa_fallback(path: str) -> Response:
    """Serve the React application for client-side routes."""
    if path.startswith("api/"):
        return no_store(
            JSONResponse({"detail": "Not Found"}, status_code=404),
        )
    return _serve_shell()
