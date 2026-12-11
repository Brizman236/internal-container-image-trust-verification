"""Sessions navigateur et protection CSRF."""

from __future__ import annotations

import secrets
from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request, status

from service_requests import db
from shared.config import Settings


@dataclass(frozen=True)
class SessionContext:
    user_id: str
    csrf_token: str


def get_session_context(request: Request) -> SessionContext | None:
    settings: Settings = request.app.state.settings
    raw_token = request.cookies.get(settings.session_cookie_name)
    if not raw_token:
        return None

    row = db.get_session(settings, raw_token)
    if row is None:
        return None
    return SessionContext(user_id=row["user_id"], csrf_token=row["csrf_token"])


def require_session(request: Request) -> SessionContext:
    session = get_session_context(request)
    if session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification requise",
        )
    return session


def require_csrf(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> SessionContext:
    settings: Settings = request.app.state.settings
    provided = request.headers.get(settings.csrf_header_name, "")
    if not provided or not secrets.compare_digest(provided, session.csrf_token):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Jeton CSRF absent ou invalide",
        )
    return session
