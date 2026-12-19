"""FastAPI application for the BuildIQ preview scaffold."""

import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel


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

DIST_DIR = Path(__file__).resolve().parents[2] / "frontend" / "dist"
ASSETS_DIR = DIST_DIR / "assets"
INDEX_FILE = DIST_DIR / "index.html"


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


@app.get("/", include_in_schema=False)
async def serve_index() -> FileResponse:
    """Serve the built React application from the API origin."""
    return FileResponse(INDEX_FILE)


@app.get("/{path:path}", include_in_schema=False)
async def serve_spa_fallback(path: str) -> FileResponse:
    """Serve the React application for client-side routes."""
    return FileResponse(INDEX_FILE)
