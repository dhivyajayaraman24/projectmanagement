"""Authentication, session and logout routes."""

from __future__ import annotations

from http import HTTPStatus
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

from api.identity_provider import (
    IdentityProvider,
    IdentityProviderError,
)
from api.session_store import SessionRecord, SessionStore

SESSION_COOKIE = "__Host-biq_session"
WELCOME_PATH = "/"
DASHBOARD_PATH = "/dashboard"
SANITIZED_OUTCOMES = {"cancelled", "incomplete", "expired"}


class SessionResponse(BaseModel):
    """Public session state returned to the browser."""

    authenticated: bool
    display_name: str | None = None
    csrf_proof: str | None = None
    sign_in_outcome: str | None = None
    preview_available: bool = True


store = SessionStore()
identity_provider = IdentityProvider()
router = APIRouter()


def no_store(response: Response) -> Response:
    """Make authentication responses private and non-cacheable."""
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Pragma"] = "no-cache"
    return response


def attach_session_cookie(response: Response, session_id: str) -> None:
    """Attach the app owner session cookie to an auth response."""
    _set_session_cookie(response, session_id)


def current_session(request: Request) -> SessionRecord | None:
    """Resolve a session without starting provider navigation."""
    return store.get_session(request.cookies.get(SESSION_COOKIE))


def require_session(request: Request) -> SessionRecord:
    """Return a live session or a sanitized 401 response."""
    session = current_session(request)
    if session is None:
        raise MissingSessionError
    return session


class MissingSessionError(Exception):
    """Raised when a protected app route is missing a live session."""


@router.get("/api/session", response_model=SessionResponse)
async def session_status(request: Request) -> JSONResponse:
    """Return session state without launching provider sign-in."""
    session = current_session(request)
    if session is None:
        outcome = request.query_params.get("signin")
        body = SessionResponse(
            authenticated=False,
            sign_in_outcome=(
                outcome if outcome in SANITIZED_OUTCOMES else None
            ),
            preview_available=True,
        )
    else:
        body = SessionResponse(
            authenticated=True,
            display_name=session.display_name,
            csrf_proof=session.csrf_proof,
            preview_available=True,
        )

    return no_store(JSONResponse(body.model_dump(exclude_none=True)))


@router.get("/auth/login")
async def login() -> Response:
    """Start a fresh authorization-code flow with PKCE."""
    attempt = store.create_attempt()
    try:
        location = identity_provider.authorization_url(attempt)
    except IdentityProviderError:
        return _welcome_redirect("incomplete")
    return no_store(
        RedirectResponse(location, status_code=HTTPStatus.FOUND),
    )


@router.get("/auth/callback")
async def callback(request: Request) -> Response:
    """Consume a provider callback and establish an app session."""
    if request.query_params.get("error"):
        store.consume_attempt(request.query_params.get("state"))
        return _welcome_redirect("cancelled")

    attempt = store.consume_attempt(request.query_params.get("state"))
    code = request.query_params.get("code")
    if attempt is None or not code:
        return _welcome_redirect("expired")

    try:
        identity = await identity_provider.exchange_callback(
            code=code,
            attempt=attempt,
        )
    except IdentityProviderError:
        return _welcome_redirect("incomplete")

    session = store.create_session(
        issuer=identity.issuer,
        subject=identity.subject,
        display_name=identity.display_name,
        token_material=identity.token_material,
    )
    response = RedirectResponse(DASHBOARD_PATH, status_code=HTTPStatus.FOUND)
    _set_session_cookie(response, session.session_id)
    return no_store(response)


@router.post("/auth/logout")
async def logout(request: Request) -> Response:
    """Invalidate the current session after origin and CSRF checks."""
    session = current_session(request)
    if session is not None:
        if not await _is_valid_logout(request, session):
            return no_store(
                JSONResponse({"detail": "Forbidden"}, status_code=403),
            )
        store.invalidate_session(session.session_id)

    response = RedirectResponse(WELCOME_PATH, status_code=HTTPStatus.SEE_OTHER)
    _clear_session_cookie(response)
    return no_store(response)


def _welcome_redirect(outcome: str) -> Response:
    """Redirect to welcome with an app-controlled outcome only."""
    response = RedirectResponse(
        f"{WELCOME_PATH}?signin={outcome}",
        status_code=HTTPStatus.FOUND,
    )
    return no_store(response)


def _set_session_cookie(response: Response, session_id: str) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        session_id,
        max_age=8 * 60 * 60,
        secure=True,
        httponly=True,
        samesite="lax",
        path="/",
    )


def _clear_session_cookie(response: Response) -> None:
    response.delete_cookie(
        SESSION_COOKIE,
        secure=True,
        httponly=True,
        samesite="lax",
        path="/",
    )


async def _is_valid_logout(
    request: Request,
    session: SessionRecord,
) -> bool:
    if not _is_same_origin(request):
        return False
    csrf_proof = request.headers.get("x-csrf-proof")
    if not csrf_proof:
        raw_body = (await request.body()).decode("utf-8")
        csrf_proof = parse_qs(raw_body).get("csrf_proof", [""])[0]
    return csrf_proof == session.csrf_proof


def _is_same_origin(request: Request) -> bool:
    expected = f"{request.url.scheme}://{request.url.netloc}"
    origin = request.headers.get("origin")
    if origin:
        return origin == expected
    referer = request.headers.get("referer")
    if referer:
        return referer.startswith(f"{expected}/")
    return False


__all__ = [
    "SESSION_COOKIE",
    "MissingSessionError",
    "attach_session_cookie",
    "current_session",
    "identity_provider",
    "require_session",
    "router",
    "store",
]
