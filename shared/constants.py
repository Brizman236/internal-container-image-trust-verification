"""Constantes métier et règles de transition partagées."""

from __future__ import annotations

REQUEST_STATUS_LABELS: dict[str, str] = {
    "submitted": "Soumise",
    "in_progress": "En cours de traitement",
    "processed": "Traitée",
    "rejected": "Rejetée",
}

STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "submitted": ("in_progress", "rejected"),
    "in_progress": ("processed", "rejected"),
    "processed": (),
    "rejected": (),
}

REQUEST_TYPE_LABELS: dict[str, str] = {
    "civil_status": "État civil",
    "urbanism": "Urbanisme",
    "tax": "Fiscalité",
    "other": "Autre",
}

# Type MIME canonique associé à chaque extension autorisée.
ALLOWED_DOCUMENT_TYPES: dict[str, str] = {
    "pdf": "application/pdf",
    "png": "image/png",
    "jpg": "image/jpeg",
    "jpeg": "image/jpeg",
    "txt": "text/plain",
}

# Signatures binaires minimales. TXT n'a pas de signature et est vérifié à part.
MAGIC_BYTES: dict[str, bytes] = {
    "pdf": b"%PDF-",
    "png": b"\x89PNG\r\n\x1a\n",
    "jpg": b"\xff\xd8\xff",
    "jpeg": b"\xff\xd8\xff",
}


def allowed_transitions(status: str) -> list[dict[str, str]]:
    return [
        {"value": value, "label": REQUEST_STATUS_LABELS[value]}
        for value in STATUS_TRANSITIONS.get(status, ())
    ]


def is_valid_transition(current: str, target: str) -> bool:
    return target in STATUS_TRANSITIONS.get(current, ())
