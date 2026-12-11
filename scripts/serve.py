"""Démarrage d'un seul service, sans Docker.

Utilisation :
    python -m scripts.serve requests
    python -m scripts.serve documents
    python -m scripts.serve notifications
    python -m scripts.serve requests --reload   # rechargement automatique

Le Makefile expose ces commandes sous la forme ``make requests``, etc. L'hôte et
le port proviennent de la configuration commune (``.env``), ce qui permet de
réutiliser le même point d'entrée dans les images de conteneur.
"""

from __future__ import annotations

import re
import secrets
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import uvicorn  # noqa: E402

from shared.config import Settings, get_settings  # noqa: E402

# nom du service -> (cible uvicorn, attribut de port dans Settings)
SERVICES: dict[str, tuple[str, str]] = {
    "requests": ("service_requests.main:create_app", "requests_port"),
    "documents": ("service_documents.main:create_app", "documents_port"),
    "notifications": ("service_notifications.main:create_app", "notifications_port"),
}


def ensure_env_file() -> None:
    """Crée ``.env`` avec un secret aléatoire s'il n'existe pas encore."""

    env_path = PROJECT_ROOT / ".env"
    example_path = PROJECT_ROOT / ".env.example"
    if env_path.exists():
        return
    if not example_path.exists():
        env_path.write_text(
            f"INTERNAL_JWT_SECRET={secrets.token_urlsafe(48)}\n", encoding="utf-8"
        )
        return

    content = example_path.read_text(encoding="utf-8")
    content = re.sub(
        r"^INTERNAL_JWT_SECRET=.*$",
        f"INTERNAL_JWT_SECRET={secrets.token_urlsafe(48)}",
        content,
        flags=re.MULTILINE,
    )
    env_path.write_text(content, encoding="utf-8")
    print("Fichier .env créé avec un secret interne aléatoire.")


def service_endpoints(settings: Settings) -> list[tuple[str, str, int]]:
    """Retourne (nom, cible uvicorn, port) pour chaque service."""

    return [
        (name, target, int(getattr(settings, port_attribute)))
        for name, (target, port_attribute) in SERVICES.items()
    ]


def main(argv: list[str] | None = None) -> None:
    arguments = sys.argv[1:] if argv is None else argv
    reload = "--reload" in arguments
    arguments = [argument for argument in arguments if argument != "--reload"]
    if len(arguments) != 1 or arguments[0] not in SERVICES:
        choices = ", ".join(SERVICES)
        raise SystemExit(f"Usage : python -m scripts.serve <{choices}> [--reload]")

    ensure_env_file()
    settings = get_settings()
    name = arguments[0]
    target, port = next(
        (target, port)
        for service_name, target, port in service_endpoints(settings)
        if service_name == name
    )
    print(f"{name} : http://{settings.service_host}:{port}")
    uvicorn.run(target, factory=True, host=settings.service_host, port=port, reload=reload)


if __name__ == "__main__":
    main()
