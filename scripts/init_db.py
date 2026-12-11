"""Initialisation idempotente des schémas SQLite des trois services."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from service_documents import db as documents_db  # noqa: E402
from service_notifications import db as notifications_db  # noqa: E402
from service_requests import db as requests_db  # noqa: E402
from shared.config import Settings, get_settings  # noqa: E402


def init_all(settings: Settings) -> None:
    requests_db.init_schema(settings)
    documents_db.init_schema(settings)
    notifications_db.init_schema(settings)


def main() -> None:
    settings = get_settings()
    init_all(settings)
    print(f"Base initialisée : {settings.database_path}")
    print(f"Répertoire des documents : {settings.upload_dir}")


if __name__ == "__main__":
    main()
