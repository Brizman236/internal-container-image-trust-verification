"""Point d'entrée du service documents.

Lancement :
    python -m uvicorn service_documents.main:create_app --factory --port 8002
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

import httpx
from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, UploadFile, status
from fastapi.responses import FileResponse

from service_documents import db
from service_documents.storage import (
    EmptyFile,
    FileTooLarge,
    UnsupportedFileType,
    delete_stored_file,
    safe_path,
    save_upload,
)
from shared.auth import get_current_user_id
from shared.config import Settings, get_settings
from shared.http import create_notification_best_effort, make_client
from shared.logging import configure_logging

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Documents"])


def serialize_document(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "original_name": row["original_name"],
        "content_type": row["content_type"],
        "size": row["size"],
        "created_at": row["created_at"],
    }


@router.get("/documents")
def list_documents(
    request: Request,
    user_id: str = Depends(get_current_user_id),
) -> dict:
    settings: Settings = request.app.state.settings
    rows = db.list_documents(settings, user_id)
    return {"items": [serialize_document(row) for row in rows]}


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    user_id: str = Depends(get_current_user_id),
) -> dict:
    settings: Settings = request.app.state.settings
    try:
        stored = await save_upload(file, settings)
    except UnsupportedFileType as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc
    except FileTooLarge as exc:
        raise HTTPException(status_code=413, detail=str(exc)) from exc
    except EmptyFile as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    finally:
        await file.close()

    try:
        row = db.create_document(
            settings,
            owner_id=user_id,
            original_name=stored.original_name,
            stored_name=stored.stored_name,
            content_type=stored.content_type,
            size=stored.size,
        )
    except Exception:
        delete_stored_file(settings, stored.stored_name)
        raise

    await create_notification_best_effort(
        request.app.state.notifications_client,
        settings,
        user_id,
        "Document déposé",
        f"Votre document « {row['original_name']} » a bien été déposé.",
    )
    return serialize_document(row)


@router.get("/documents/{document_id}")
def get_document(
    request: Request,
    document_id: str,
    user_id: str = Depends(get_current_user_id),
) -> dict:
    settings: Settings = request.app.state.settings
    row = db.get_document(settings, document_id, user_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable"
        )
    return serialize_document(row)


@router.get("/documents/{document_id}/download")
def download_document(
    request: Request,
    document_id: str,
    user_id: str = Depends(get_current_user_id),
) -> FileResponse:
    settings: Settings = request.app.state.settings
    row = db.get_document(settings, document_id, user_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable"
        )

    try:
        path = safe_path(settings, row["stored_name"])
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document introuvable"
        ) from exc

    if not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Fichier introuvable"
        )

    return FileResponse(
        path,
        media_type=row["content_type"],
        filename=row["original_name"],
    )


def create_app(
    settings: Settings | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    notifications_client = make_client(
        settings.notifications_service_url, settings, transport
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_schema(settings)
        try:
            yield
        finally:
            await notifications_client.aclose()

    app = FastAPI(
        title="Service Documents — Lab 1",
        description="Dépôt, consultation et téléchargement sécurisés de documents.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.notifications_client = notifications_client
    app.include_router(router)

    @app.get("/health", tags=["Santé"])
    def health() -> dict:
        return {"status": "ok", "service": "documents"}

    return app
