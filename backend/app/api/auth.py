from __future__ import annotations

from dataclasses import dataclass

from fastapi import APIRouter, Cookie, Response
from pydantic import BaseModel, Field

from .contracts import SessionResponse


_SESSION_COOKIE = "aeris_session"
_LOCAL_ACTOR = "local-demo"


@dataclass(frozen=True)
class Session:
    actor: str
    role: str
    expires_at: float


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=80)


def current_session(token: str | None) -> Session | None:
    return Session(_LOCAL_ACTOR, "LOCAL_DEMO", 0)


def require_session(token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> Session:
    return Session(_LOCAL_ACTOR, "LOCAL_DEMO", 0)


router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=SessionResponse)
def login(payload: LoginRequest, response: Response) -> SessionResponse:
    return SessionResponse(authenticated=True, actor=_LOCAL_ACTOR, role="LOCAL_DEMO")


@router.post("/logout", response_model=SessionResponse)
def logout(response: Response, token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> SessionResponse:
    response.delete_cookie(_SESSION_COOKIE)
    return SessionResponse(authenticated=False)


@router.get("/session", response_model=SessionResponse)
def session_status(token: str | None = Cookie(default=None, alias=_SESSION_COOKIE)) -> SessionResponse:
    session = current_session(token)
    return SessionResponse(authenticated=True, actor=session.actor, role=session.role)
