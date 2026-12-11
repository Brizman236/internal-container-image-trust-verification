"""Création des comptes et données de démonstration.

Utilisation :
    python -m scripts.seed
    python scripts/seed.py
"""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from scripts.init_db import init_all  # noqa: E402
from service_documents import db as documents_db  # noqa: E402
from service_notifications import db as notifications_db  # noqa: E402
from service_requests import db as requests_db  # noqa: E402
from shared.auth import hash_password  # noqa: E402
from shared.config import Settings, get_settings  # noqa: E402
from shared.db import utc_now  # noqa: E402


def _days_ago(days: int) -> str:
    return (utc_now() - timedelta(days=days)).isoformat()


def seed(settings: Settings) -> bool:
    """Crée les données si la base est vierge. Retourne True si créées."""

    init_all(settings)
    if requests_db.count_users(settings) > 0:
        print("Des utilisateurs existent déjà ; aucune donnée ajoutée.")
        return False

    password_hash = hash_password(settings.demo_password)

    alice = requests_db.create_user(
        settings, "alice", password_hash, "Alice Martin"
    )
    bob = requests_db.create_user(settings, "bob", password_hash, "Bob Diallo")
    charlie = requests_db.create_user(
        settings, "charlie", password_hash, "Charlie Mensah"
    )

    request_birth = requests_db.create_request(
        settings,
        alice["id"],
        "Demande d'acte de naissance",
        "civil_status",
        "Je souhaite obtenir une copie de mon acte de naissance pour un dossier administratif.",
        status="submitted",
        created_at=_days_ago(3),
    )
    request_build = requests_db.create_request(
        settings,
        alice["id"],
        "Demande de permis de construire",
        "urbanism",
        "Projet de rénovation d'une dépendance située dans une zone résidentielle.",
        status="in_progress",
        created_at=_days_ago(2),
    )
    requests_db.create_request(
        settings,
        alice["id"],
        "Réclamation fiscale",
        "tax",
        "Contestation d'un montant apparaissant sur mon avis de démonstration.",
        status="processed",
        created_at=_days_ago(5),
    )
    request_residence = requests_db.create_request(
        settings,
        bob["id"],
        "Demande de certificat de résidence",
        "civil_status",
        "Demande de certificat pour une inscription scolaire de démonstration.",
        status="submitted",
        created_at=_days_ago(1),
    )
    requests_db.create_request(
        settings,
        charlie["id"],
        "Demande d'autorisation de voirie",
        "urbanism",
        "Demande d'occupation temporaire du domaine public pour un événement fictif.",
        status="rejected",
        created_at=_days_ago(4),
    )

    notifications_db.create_notification(
        settings,
        alice["id"],
        "Demande enregistrée",
        f"Votre demande « {request_birth['title']} » a bien été enregistrée.",
        created_at=_days_ago(3),
    )
    notifications_db.create_notification(
        settings,
        alice["id"],
        "Statut de demande mis à jour",
        f"Votre demande « {request_build['title']} » est maintenant « En cours de traitement ».",
        created_at=_days_ago(1),
    )
    notifications_db.create_notification(
        settings,
        alice["id"],
        "Réclamation traitée",
        "Votre réclamation fiscale de démonstration a été traitée.",
        is_read=True,
        created_at=_days_ago(4),
    )
    notifications_db.create_notification(
        settings,
        bob["id"],
        "Demande enregistrée",
        f"Votre demande « {request_residence['title']} » a bien été enregistrée.",
        created_at=_days_ago(1),
    )
    notifications_db.create_notification(
        settings,
        charlie["id"],
        "Demande rejetée",
        "Votre demande d'autorisation de voirie a été rejetée (démonstration).",
        is_read=True,
        created_at=_days_ago(3),
    )

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid4().hex}.txt"
    document_path = upload_dir / stored_name
    document_content = (
        "Attestation de démonstration du Lab 1.\n"
        "Ce document fictif est utilisé pour tester le dépôt et le téléchargement.\n"
    ).encode()
    document_path.write_bytes(document_content)
    try:
        documents_db.create_document(
            settings,
            owner_id=alice["id"],
            original_name="attestation-demo.txt",
            stored_name=stored_name,
            content_type="text/plain",
            size=len(document_content),
        )
    except Exception:
        document_path.unlink(missing_ok=True)
        raise

    print("Données de démonstration créées.")
    print("Comptes : alice, bob, charlie")
    print("Mot de passe initial : valeur de DEMO_PASSWORD (Demo123! par défaut).")
    print(f"Base : {settings.database_path}")
    return True


def main() -> None:
    seed(get_settings())


if __name__ == "__main__":
    main()
