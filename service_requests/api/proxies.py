"""Proxy REST vers les services documents et notifications.

Le navigateur ne parle qu'à ce service. Chaque appel interne porte un JWT court
qui identifie l'utilisateur authentifié.
"""

from __future__ import annotations

from typing import Any

import httpx
from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from starlette.background import BackgroundTask
from starlette.responses import StreamingResponse

from service_requests.security import SessionContext, require_csrf, require_session
from shared.auth import create_internal_token
from shared.config import Settings

router = APIRouter(prefix="/api", tags=["Proxy interne"])


def _internal_headers(request: Request, user_id: str) -> dict[str, str]:
    settings: Settings = request.app.state.settings
    token = create_internal_token(settings, user_id)
    return {"Authorization": f"Bearer {token}"}


def _upstream_detail(response: httpx.Response) -> str:
    try:
        payload = response.json()
    except ValueError:
        return "Réponse invalide du service appelé"
    detail = payload.get("detail") if isinstance(payload, dict) else None
    return detail if isinstance(detail, str) else "Erreur du service appelé"


def _map_upstream_status(code: int) -> int:
    if code in (401, 403):
        return status.HTTP_502_BAD_GATEWAY
    if code == 503:
        return status.HTTP_503_SERVICE_UNAVAILABLE
    if code >= 500:
        return status.HTTP_502_BAD_GATEWAY
    return code


async def _request_json(
    client: httpx.AsyncClient,
    method: str,
    path: str,
    *,
    headers: dict[str, str],
    **kwargs: Any,
) -> dict:
    try:
        response = await client.request(method, path, headers=headers, **kwargs)
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service appelé indisponible",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=_map_upstream_status(response.status_code),
            detail=_upstream_detail(response),
        )

    try:
        payload = response.json()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Réponse invalide du service appelé",
        ) from exc
    return payload


@router.get("/documents")
async def list_documents(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> dict:
    client: httpx.AsyncClient = request.app.state.documents_client
    return await _request_json(
        client,
        "GET",
        "/api/documents",
        headers=_internal_headers(request, session.user_id),
    )


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    session: SessionContext = Depends(require_csrf),
) -> dict:
    settings: Settings = request.app.state.settings
    client: httpx.AsyncClient = request.app.state.documents_client

    try:
        content = await file.read()
    finally:
        await file.close()

    if not content:
        raise HTTPException(status_code=422, detail="Le fichier est vide")
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Fichier trop volumineux (maximum {settings.max_upload_mb} Mo)",
        )

    return await _request_json(
        client,
        "POST",
        "/api/documents",
        headers=_internal_headers(request, session.user_id),
        files={
            "file": (
                file.filename or "document",
                content,
                file.content_type or "application/octet-stream",
            )
        },
    )


@router.get("/documents/{document_id}/download")
async def download_document(
    request: Request,
    document_id: str,
    session: SessionContext = Depends(require_session),
) -> StreamingResponse:
    client: httpx.AsyncClient = request.app.state.documents_client
    internal_request = client.build_request(
        "GET",
        f"/api/documents/{document_id}/download",
        headers=_internal_headers(request, session.user_id),
    )

    try:
        upstream = await client.send(internal_request, stream=True)
    except httpx.RequestError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service de documents indisponible",
        ) from exc

    if upstream.status_code != 200:
        await upstream.aread()
        detail = _upstream_detail(upstream)
        await upstream.aclose()
        raise HTTPException(
            status_code=_map_upstream_status(upstream.status_code),
            detail=detail,
        )

    headers = {}
    if "content-disposition" in upstream.headers:
        headers["Content-Disposition"] = upstream.headers["content-disposition"]

    return StreamingResponse(
        upstream.aiter_raw(),
        media_type=upstream.headers.get("content-type", "application/octet-stream"),
        headers=headers,
        background=BackgroundTask(upstream.aclose),
    )


@router.get("/notifications")
async def list_notifications(
    request: Request,
    session: SessionContext = Depends(require_session),
) -> dict:
    client: httpx.AsyncClient = request.app.state.notifications_client
    return await _request_json(
        client,
        "GET",
        "/api/notifications",
        headers=_internal_headers(request, session.user_id),
    )


@router.patch("/notifications/{notification_id}/read")
async def mark_notification_read(
    request: Request,
    notification_id: str,
    session: SessionContext = Depends(require_csrf),
) -> dict:
    client: httpx.AsyncClient = request.app.state.notifications_client
    return await _request_json(
        client,
        "PATCH",
        f"/api/notifications/{notification_id}/read",
        headers=_internal_headers(request, session.user_id),
    )
