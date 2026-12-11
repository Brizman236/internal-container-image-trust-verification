"""Connexion, déconnexion et session courante."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from service_requests import db
from service_requests.schemas import LoginPayload
from service_requests.security import SessionContext, require_csrf, require_session
from service_requests.serializers import serialize_user
from shared.auth import verify_dummy_password, verify_password
from shared.config import Settings

router = APIRouter(prefix="/api/auth", tags=["Authentification"])


@router.post("/login")
def login(payload: LoginPayload, request: Request, response: Response) -> dict:
    settings: Settings = request.app.state.settings
    user = db.get_user_by_username(settings, payload.username)

    if user is None:
        verify_dummy_password(payload.password)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides",
        )

    if not verify_password(user["password_hash"], payload.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides",
        )

    raw_token, csrf_token = db.create_session(
        settings, user["id"], settings.session_ttl_hours
    )
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        max_age=settings.session_ttl_hours * 3600,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )
    return {"user": serialize_user(user), "csrf_token": csrf_token}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    session: SessionContext = Depends(require_csrf),
) -> Response:
    settings: Settings = request.app.state.settings
    raw_token = request.cookies.get(settings.session_cookie_name)
    if raw_token:
        db.delete_session(settings, raw_token)
    response.delete_cookie(
        key=settings.session_cookie_name,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me")
def me(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> dict:
    settings: Settings = request.app.state.settings
    user = db.get_user_by_id(settings, session.user_id)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session invalide",
        )
    return {"user": serialize_user(user), "csrf_token": session.csrf_token}
