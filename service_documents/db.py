"""Schéma et dépôt de données du service documents.

Le service est propriétaire de la table documents et ne consulte jamais users.
L'identité de l'utilisateur vient exclusivement du JWT interne.
"""

from __future__ import annotations

from typing import Any

from shared.config import Settings
from shared.db import connect, new_id, utc_now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL,
    original_name TEXT NOT NULL,
    stored_name TEXT NOT NULL UNIQUE,
    content_type TEXT NOT NULL,
    size INTEGER NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_documents_owner ON documents(owner_id);
CREATE INDEX IF NOT EXISTS idx_documents_owner_created ON documents(owner_id, created_at);
"""


def init_schema(settings: Settings) -> None:
    with connect(settings) as connection:
        connection.executescript(SCHEMA)


def create_document(
    settings: Settings,
    *,
    owner_id: str,
    original_name: str,
    stored_name: str,
    content_type: str,
    size: int,
) -> dict[str, Any]:
    document_id = new_id()
    created_at = utc_now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO documents
                (id, owner_id, original_name, stored_name, content_type, size, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                document_id,
                owner_id,
                original_name,
                stored_name,
                content_type,
                size,
                created_at,
            ),
        )
        row = connection.execute(
            "SELECT * FROM documents WHERE id = ?", (document_id,)
        ).fetchone()
    return dict(row)


def list_documents(settings: Settings, owner_id: str) -> list[dict[str, Any]]:
    with connect(settings) as connection:
        rows = connection.execute(
            """
            SELECT * FROM documents
            WHERE owner_id = ?
            ORDER BY created_at DESC
            """,
            (owner_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_document(
    settings: Settings, document_id: str, owner_id: str
) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM documents WHERE id = ? AND owner_id = ?",
            (document_id, owner_id),
        ).fetchone()
    return dict(row) if row else None
