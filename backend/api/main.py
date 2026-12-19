"""FastAPI application for the BuildIQ preview scaffold."""

import os
from pathlib import Path

from fastapi import FastAPI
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
