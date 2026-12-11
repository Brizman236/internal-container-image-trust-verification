"""Sérialisation JSON stable des objets métier."""

from __future__ import annotations

from typing import Any

from shared.constants import (
    REQUEST_STATUS_LABELS,
    REQUEST_TYPE_LABELS,
    allowed_transitions,
)


def serialize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "username": user["username"],
        "display_name": user["display_name"],
    }


def serialize_request(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "type": row["type"],
        "type_label": REQUEST_TYPE_LABELS.get(row["type"], row["type"]),
        "description": row["description"],
        "status": row["status"],
        "status_label": REQUEST_STATUS_LABELS.get(row["status"], row["status"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
        "allowed_transitions": allowed_transitions(row["status"]),
    }


def serialize_document(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "original_name": row["original_name"],
        "content_type": row["content_type"],
        "size": row["size"],
        "created_at": row["created_at"],
    }


def serialize_notification(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "title": row["title"],
        "message": row["message"],
        "is_read": bool(row["is_read"]),
        "created_at": row["created_at"],
    }
