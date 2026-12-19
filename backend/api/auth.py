"""Authentication, session and logout routes."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from http import HTTPStatus
from typing import Annotated
from urllib.parse import parse_qs

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel

from api.identity_provider import (
    IdentityProvider,
    IdentityProviderError,
    callback_failure_outcome,
)
from api.session_store import SessionRecord, SessionStore

SESSION_COOKIE = "__Host-biq_session"
WELCOME_PATH = "/"
DASHBOARD_PATH = "/dashboard"
SANITIZED_OUTCOMES = {"cancelled", "incomplete", "expired"}
SECURITY_AUDIT_RETENTION_DAYS = 90
SECURITY_AUDIT_LOGGER = "buildiq.security_audit"


class SessionResponse(BaseModel):
    """Public session state returned to the browser."""

    authenticated: bool
    display_name: str | None = None
    csrf_proof: str | None = None
    sign_in_outcome: str | None = None
    preview_available: bool = True


_session_store = SessionStore()
_identity_provider = IdentityProvider()
router = APIRouter()


def get_session_store() -> SessionStore:
    """Return the configured server-side session store."""
    return _session_store


def get_identity_provider() -> IdentityProvider:
    """Return the configured managed identity provider."""
    return _identity_provider


SessionStoreDependency = Annotated[SessionStore, Depends(get_session_store)]
IdentityProviderDependency = Annotated[
    IdentityProvider,
    Depends(get_identity_provider),
]


def no_store(response: Response) -> Response:
    """Make authentication responses private and non-cacheable."""
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["Pragma"] = "no-cache"
    return response


def attach_session_cookie(response: Response, session_id: str) -> None:
    """Attach the app owner session cookie to an auth response."""
    _set_session_cookie(response, session_id)


def current_session(
    request: Request,
    session_store: SessionStore,
) -> SessionRecord | None:
    """Resolve a session without starting provider navigation."""
    return session_store.get_session(request.cookies.get(SESSION_COOKIE))


def require_session(
    request: Request,
    session_store: SessionStore,
) -> SessionRecord:
    """Return a live session or a sanitized 401 response."""
    session = current_session(request, session_store)
    if session is None:
        record_security_audit(
            "access_denial",
            "denied",
            request=request,
        )
        raise MissingSessionError
    return session


class MissingSessionError(Exception):
    """Raised when a protected app route is missing a live session."""


@router.get("/api/session", response_model=SessionResponse)
async def session_status(
    request: Request,
    session_store: SessionStoreDependency,
) -> JSONResponse:
    """Return session state without launching provider sign-in."""
    session = current_session(request, session_store)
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
async def login(
    session_store: SessionStoreDependency,
    provider: IdentityProviderDependency,
) -> Response:
    """Start a fresh authorization-code flow with PKCE."""
    attempt = session_store.create_attempt()
    try:
        location = provider.authorization_url(attempt)
    except IdentityProviderError:
        record_security_audit("sign_in", "incomplete")
        return _welcome_redirect("incomplete")
    record_security_audit("sign_in", "started")
    return no_store(
        RedirectResponse(location, status_code=HTTPStatus.FOUND),
    )


@router.get("/auth/callback")
async def callback(
    request: Request,
    session_store: SessionStoreDependency,
    provider: IdentityProviderDependency,
) -> Response:
    """Consume a provider callback and establish an app session."""
    has_error = bool(request.query_params.get("error"))
    state = request.query_params.get("state")
    code = request.query_params.get("code")
    if has_error:
        session_store.consume_attempt(request.query_params.get("state"))
        record_security_audit(
            "callback_validation",
            "cancelled",
            request=request,
        )
        return _welcome_redirect("cancelled")

    attempt = session_store.consume_attempt(state)
    callback_outcome = callback_failure_outcome(
        has_error=has_error,
        has_attempt=attempt is not None,
        has_code=bool(code),
    )
    if callback_outcome is not None:
        record_security_audit(
            "callback_validation",
            callback_outcome,
            request=request,
        )
        return _welcome_redirect(callback_outcome)

    try:
        identity = await provider.exchange_callback(
            code=code,
            attempt=attempt,
        )
    except IdentityProviderError:
        record_security_audit(
            "callback_validation",
            "incomplete",
            request=request,
        )
        return _welcome_redirect("incomplete")

    session = session_store.create_session(
        issuer=identity.issuer,
        subject=identity.subject,
        display_name=identity.display_name,
        token_material=identity.token_material,
    )
    record_security_audit(
        "callback_validation",
        "accepted",
        request=request,
        issuer=identity.issuer,
        subject=identity.subject,
    )
    response = RedirectResponse(DASHBOARD_PATH, status_code=HTTPStatus.FOUND)
    _set_session_cookie(response, session.session_id)
    return no_store(response)


@router.post("/auth/logout")
async def logout(
    request: Request,
    session_store: SessionStoreDependency,
) -> Response:
    """Invalidate the current session after origin and CSRF checks."""
    session = current_session(request, session_store)
    if session is not None:
        if not await _is_valid_logout(request, session):
            record_security_audit(
                "logout",
                "denied",
                request=request,
                session=session,
            )
            return no_store(
                JSONResponse({"detail": "Forbidden"}, status_code=403),
            )
        session_store.invalidate_session(session.session_id)
        record_security_audit(
            "logout",
            "completed",
            request=request,
            session=session,
        )

    response = RedirectResponse(WELCOME_PATH, status_code=HTTPStatus.SEE_OTHER)
    _clear_session_cookie(response)
    return no_store(response)


def record_security_audit(
    event_type: str,
    outcome: str,
    *,
    request: Request | None = None,
    session: SessionRecord | None = None,
    issuer: str | None = None,
    subject: str | None = None,
) -> None:
    """Emit a security audit event with only permitted identifiers."""
    event = {
        "timestamp": datetime.now(UTC).isoformat(),
        "event_type": event_type,
        "outcome": outcome,
        "retention_days": SECURITY_AUDIT_RETENTION_DAYS,
        "access": "restricted_operator",
    }
    if request is not None:
        correlation_id = request.headers.get("x-correlation-id")
        if correlation_id:
            event["correlation_id"] = correlation_id[:128]
    resolved_issuer = issuer or (session.issuer if session else None)
    resolved_subject = subject or (session.subject if session else None)
    if resolved_issuer:
        event["issuer"] = resolved_issuer
    if resolved_subject:
        event["subject"] = resolved_subject

    logging.getLogger(SECURITY_AUDIT_LOGGER).info(
        json.dumps(event, sort_keys=True),
    )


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
    "SECURITY_AUDIT_RETENTION_DAYS",
    "SESSION_COOKIE",
    "MissingSessionError",
    "attach_session_cookie",
    "current_session",
    "get_identity_provider",
    "get_session_store",
    "record_security_audit",
    "require_session",
    "router",
]
