"""Connexion SQLite commune et utilitaire de temps."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from shared.config import Settings


def utc_now() -> datetime:
    return datetime.now(UTC)


def utc_now_iso() -> str:
    return utc_now().isoformat()


def new_id() -> str:
    return str(uuid4())


@contextmanager
def connect(settings: Settings) -> Iterator[sqlite3.Connection]:
    """Ouvre une connexion configurée pour un accès concurrent local.

    WAL permet à plusieurs processus de lire pendant qu'un autre écrit.
    ``busy_timeout`` évite les erreurs SQLITE_BUSY immédiates.
    """

    database_path = Path(settings.database_path)
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 5000")
    connection.execute("PRAGMA journal_mode = WAL")

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
