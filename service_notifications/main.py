"""Point d'entrée du service notifications.

Lancement :
    python -m uvicorn service_notifications.main:create_app --factory --port 8003
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field

from service_notifications import db
from shared.auth import get_current_user_id
from shared.config import Settings, get_settings
from shared.logging import configure_logging


class NotificationCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    title: str = Field(min_length=1, max_length=120)
    message: str = Field(min_length=1, max_length=1000)


def serialize_notification(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "message": row["message"],
        "is_read": bool(row["is_read"]),
        "created_at": row["created_at"],
    }


def _build_router(settings: Settings) -> APIRouter:
    api = APIRouter(tags=["Notifications"])

    @api.get("/api/notifications")
    def list_notifications(
        user_id: str = Depends(get_current_user_id),
    ) -> dict:
        rows = db.list_notifications(settings, user_id)
        return {
            "items": [serialize_notification(row) for row in rows],
            "unread_count": db.unread_count(settings, user_id),
        }

    @api.patch("/api/notifications/{notification_id}/read")
    def mark_notification_read(
        notification_id: str,
        user_id: str = Depends(get_current_user_id),
    ) -> dict:
        row = db.mark_read(settings, notification_id, user_id)
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Notification introuvable",
            )
        return serialize_notification(row)

    @api.post("/internal/notifications", status_code=status.HTTP_201_CREATED)
    def create_notification(
        payload: NotificationCreate,
        user_id: str = Depends(get_current_user_id),
    ) -> dict:
        row = db.create_notification(
            settings,
            user_id=user_id,
            title=payload.title,
            message=payload.message,
        )
        return serialize_notification(row)

    return api


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        db.init_schema(settings)
        yield

    app = FastAPI(
        title="Service Notifications — Lab 1",
        description="Notifications locales liées aux demandes et aux documents.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.include_router(_build_router(settings))

    @app.get("/health", tags=["Santé"])
    def health() -> dict:
        return {"status": "ok", "service": "notifications"}

    return app
