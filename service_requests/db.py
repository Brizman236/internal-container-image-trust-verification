"""Schéma et dépôt de données du service requests.

Ce service est propriétaire des tables users, sessions et requests. Il ne touche
jamais aux tables documents ou notifications.
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import timedelta
from typing import Any

from shared.config import Settings
from shared.constants import REQUEST_STATUS_LABELS
from shared.db import connect, new_id, utc_now, utc_now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    display_name TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at INTEGER NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_sessions_expires ON sessions(expires_at);

CREATE TABLE IF NOT EXISTS requests (
    id TEXT PRIMARY KEY,
    owner_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    type TEXT NOT NULL,
    description TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('submitted', 'in_progress', 'processed', 'rejected')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_requests_owner ON requests(owner_id);
CREATE INDEX IF NOT EXISTS idx_requests_owner_status ON requests(owner_id, status);
CREATE INDEX IF NOT EXISTS idx_requests_created ON requests(owner_id, created_at);
"""


def init_schema(settings: Settings) -> None:
    with connect(settings) as connection:
        connection.executescript(SCHEMA)


def _hash_session_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def count_users(settings: Settings) -> int:
    with connect(settings) as connection:
        row = connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()
    return int(row["total"])


def create_user(
    settings: Settings,
    username: str,
    password_hash: str,
    display_name: str,
) -> dict[str, Any]:
    user_id = new_id()
    created_at = utc_now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO users (id, username, password_hash, display_name, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, username, password_hash, display_name, created_at),
        )
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row)


def get_user_by_username(settings: Settings, username: str) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE username = ?", (username,)
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(settings: Settings, user_id: str) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def create_session(
    settings: Settings,
    user_id: str,
    ttl_hours: int,
) -> tuple[str, str]:
    raw_token = secrets.token_urlsafe(32)
    session_id = _hash_session_token(raw_token)
    csrf_token = secrets.token_urlsafe(32)
    created_at = utc_now_iso()
    expires_at = int((utc_now() + timedelta(hours=ttl_hours)).timestamp())

    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO sessions (id, user_id, csrf_token, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (session_id, user_id, csrf_token, created_at, expires_at),
        )
    return raw_token, csrf_token


def get_session(settings: Settings, raw_token: str) -> dict[str, Any] | None:
    session_id = _hash_session_token(raw_token)
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM sessions WHERE id = ?", (session_id,)
        ).fetchone()
        if row is None:
            return None
        if int(row["expires_at"]) <= int(utc_now().timestamp()):
            connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
            return None
    return dict(row)


def delete_session(settings: Settings, raw_token: str) -> None:
    session_id = _hash_session_token(raw_token)
    with connect(settings) as connection:
        connection.execute("DELETE FROM sessions WHERE id = ?", (session_id,))


def create_request(
    settings: Settings,
    owner_id: str,
    title: str,
    request_type: str,
    description: str,
    *,
    status: str = "submitted",
    created_at: str | None = None,
) -> dict[str, Any]:
    request_id = new_id()
    created = created_at or utc_now_iso()
    with connect(settings) as connection:
        connection.execute(
            """
            INSERT INTO requests
                (id, owner_id, title, type, description, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                request_id,
                owner_id,
                title,
                request_type,
                description,
                status,
                created,
                created,
            ),
        )
        row = connection.execute(
            "SELECT * FROM requests WHERE id = ?", (request_id,)
        ).fetchone()
    return dict(row)


def list_requests(settings: Settings, owner_id: str) -> list[dict[str, Any]]:
    with connect(settings) as connection:
        rows = connection.execute(
            """
            SELECT * FROM requests
            WHERE owner_id = ?
            ORDER BY created_at DESC
            """,
            (owner_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def get_request(
    settings: Settings, request_id: str, owner_id: str
) -> dict[str, Any] | None:
    with connect(settings) as connection:
        row = connection.execute(
            "SELECT * FROM requests WHERE id = ? AND owner_id = ?",
            (request_id, owner_id),
        ).fetchone()
    return dict(row) if row else None


def update_request_status(
    settings: Settings,
    request_id: str,
    owner_id: str,
    new_status: str,
) -> dict[str, Any] | None:
    with connect(settings) as connection:
        cursor = connection.execute(
            """
            UPDATE requests
            SET status = ?, updated_at = ?
            WHERE id = ? AND owner_id = ?
            """,
            (new_status, utc_now_iso(), request_id, owner_id),
        )
        if cursor.rowcount == 0:
            return None
        row = connection.execute(
            "SELECT * FROM requests WHERE id = ? AND owner_id = ?",
            (request_id, owner_id),
        ).fetchone()
    return dict(row) if row else None


def count_requests_by_status(settings: Settings, owner_id: str) -> dict[str, int]:
    counts = {status: 0 for status in REQUEST_STATUS_LABELS}
    with connect(settings) as connection:
        rows = connection.execute(
            """
            SELECT status, COUNT(*) AS total
            FROM requests
            WHERE owner_id = ?
            GROUP BY status
            """,
            (owner_id,),
        ).fetchall()
    for row in rows:
        counts[row["status"]] = int(row["total"])
    return counts
