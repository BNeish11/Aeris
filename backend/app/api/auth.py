from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass

from fastapi import APIRouter, Cookie, HTTPException, Response, status
from pydantic import BaseModel, Field

from .contracts import SessionResponse


_SESSION_COOKIE = "aeris_session"
_SESSION_TTL = 60 * 60 * 8
_PASSWORD_SALT = b"aeris-local-demo-coo-v1"
_PASSWORD_HASH = hashlib.pbkdf2_hmac(
    "sha256", b"aeris-demo", _PASSWORD_SALT, 120_000
)


@dataclass(frozen=True)
class Session:
    actor: str
    role: str
    expires_at: float


_sessions: dict[str, Session] = {}


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)


def _valid_credentials(username: str, password: str) -> bool:
    supplied = hashlib.pbkdf2_hmac(
        "sha256", password.encode(), _PASSWORD_SALT, 120_000
    )
    return username == "coo" and hmac.compare_digest(supplied, _PASSWORD_HASH)


def current_session(token: str | None) -> Session | None:
    if not token:
        return None
    session = _sessions.get(token)
    if session is None:
        return None
    import time

    if session.expires_at <= time.time():
        _sessions.pop(token, None)
        return None
    return session


def require_session(token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> Session:
    session = current_session(token)
    if session is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="authentication_required")
    return session


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=SessionResponse)
def login(payload: LoginRequest, response: Response) -> SessionResponse:
    if not _valid_credentials(payload.username, payload.password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="invalid_credentials")
    import time

    token = secrets.token_urlsafe(32)
    _sessions[token] = Session("coo", "COO", time.time() + _SESSION_TTL)
    response.set_cookie(
        _SESSION_COOKIE,
        token,
        httponly=True,
        samesite="lax",
        secure=False,
        max_age=_SESSION_TTL,
    )
    return SessionResponse(authenticated=True, actor="coo", role="COO")


@router.post("/logout", response_model=SessionResponse)
def logout(response: Response, token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> SessionResponse:
    if token:
        _sessions.pop(token, None)
    response.delete_cookie(_SESSION_COOKIE)
    return SessionResponse(authenticated=False)


@router.get("/session", response_model=SessionResponse)
def session_status(token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> SessionResponse:
    session = current_session(token)
    if session is None:
        return SessionResponse(authenticated=False)
    return SessionResponse(authenticated=True, actor=session.actor, role=session.role)
