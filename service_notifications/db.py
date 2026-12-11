"""Schéma et dépôt de données du service notifications.

Le service est propriétaire de la table notifications et ne consulte jamais
users. Le destinataire vient du JWT interne (claim sub).
"""

from __future__ import annotations

from typing import Any

from shared.config import Settings
from shared.db import connect, new_id, utc_now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS notifications (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    is_read INTEGER NOT NULL DEFAULT 0 CHECK (is_read IN (0, 1)),
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications(user_id);
CREATE INDEX IF NOT EXISTS idx_notifications_user_read ON notifications(user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_notifications_user_created ON notifications(user_id, created_at);
"""


def init_schema(settings: Settings) -> None:
    with connect(settings) as connection:
        connection.executescript(SCHEMA)


def create_notification(
    settings: Settings,
    user_id: str,
    title: str,
    message: str,
    *,
    is_read: bool = False,
    created_at: str | None = None,
) -> dict[str, Any]:
    notification_id = new_id()
    created = created_at or utc_now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO notifications
                (id, user_id, title, message, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (notification_id, user_id, title, message, int(is_read), created),
        )
        row = connection.execute(
            "SELECT * FROM notifications WHERE id = ?", (notification_id,)
        ).fetchone()
    return dict(row)


def list_notifications(settings: Settings, user_id: str) -> list[dict[str, Any]]:
    with connect(settings) as connection:
        rows = connection.execute(
            """
            SELECT * FROM notifications
            WHERE user_id = ?
            ORDER BY created_at DESC
            """,
            (user_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def unread_count(settings: Settings, user_id: str) -> int:
    with connect(settings) as connection:
        row = connection.execute(
            """
            SELECT COUNT(*) AS total
            FROM notifications
            WHERE user_id = ? AND is_read = 0
            """,
            (user_id,),
        ).fetchone()
    return int(row["total"])


def get_notification(
    settings: Settings, notification_id: str, user_id: str
) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM notifications WHERE id = ? AND user_id = ?",
            (notification_id, user_id),
        ).fetchone()
    return dict(row) if row else None


def mark_read(
    settings: Settings, notification_id: str, user_id: str
) -> dict[str, Any] | None:
    with connect(settings) as connection:
        cursor = connection.execute(
            """
            UPDATE notifications
            SET is_read = 1
            WHERE id = ? AND user_id = ?
            """,
            (notification_id, user_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM notifications WHERE id = ? AND user_id = ?",
            (notification_id, user_id),
        ).fetchone()
    return dict(row) if row else None
