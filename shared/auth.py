"""Hachage Argon2, jetons internes signés et dépendance FastAPI."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import HTTPException, Request, status

from shared.config import Settings

_password_hasher = PasswordHasher()

# Utilisé pour égaliser approximativement le temps de réponse quand le compte
# n'existe pas. Le hash est calculé une seule fois au chargement du module.
_DUMMY_HASH = _password_hasher.hash("timing-equalization-only")


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def verify_dummy_password(password: str) -> None:
    """Consomme un temps comparable à une vérification réelle."""

    verify_password(_DUMMY_HASH, password)


def create_internal_token(
    settings: Settings,
    user_id: str,
    *,
    now: datetime | None = None,
) -> str:
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(seconds=settings.internal_jwt_ttl_seconds)
    payload: dict[str, Any] = {
        "sub": user_id,
        "iss": settings.internal_jwt_issuer,
        "aud": settings.internal_jwt_audience,
        "iat": int(issued_at.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": uuid4().hex,
    }
    return jwt.encode(payload, settings.internal_jwt_secret, algorithm="HS256")


def decode_internal_token(settings: Settings, token: str) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            settings.internal_jwt_secret,
            algorithms=["HS256"],
            audience=settings.internal_jwt_audience,
            issuer=settings.internal_jwt_issuer,
            options={"require": ["exp", "iat", "sub", "iss", "aud"]},
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton interne invalide ou expiré",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc


def get_current_user_id(request: Request) -> str:
    """Dépendance des services internes : extrait ``sub`` du JWT Bearer."""

    authorization = request.headers.get("Authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentification interne requise",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_internal_token(request.app.state.settings, token)
    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Jeton interne invalide",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return subject
