"""Validation et stockage physique des fichiers déposés.

Le nom fourni par le client n'est jamais utilisé comme chemin. Le fichier est
écrit sous un UUID, après vérification de l'extension, de la taille et de la
signature binaire.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from uuid import uuid4

from fastapi import UploadFile

from shared.config import Settings
from shared.constants import ALLOWED_DOCUMENT_TYPES, MAGIC_BYTES


class UnsupportedFileType(Exception):
    pass


class FileTooLarge(Exception):
    pass


class EmptyFile(Exception):
    pass


@dataclass(frozen=True)
class StoredFile:
    original_name: str
    stored_name: str
    content_type: str
    size: int


def sanitize_filename(name: str) -> str:
    cleaned = (name or "").replace("\x00", "").strip()
    cleaned = Path(cleaned).name
    if not cleaned or cleaned in {".", ".."}:
        cleaned = "document"
    return cleaned[:255]


def _validate_magic(extension: str, header: bytes) -> None:
    expected = MAGIC_BYTES.get(extension)
    if expected is not None:
        if not header.startswith(expected):
            raise UnsupportedFileType(
                "Le contenu du fichier ne correspond pas à son extension"
            )
        return

    # Pour les fichiers texte, on refuse les octets binaires évidents.
    if extension == "txt" and b"\x00" in header:
        raise UnsupportedFileType("Le fichier texte contient des données binaires")


async def save_upload(file: UploadFile, settings: Settings) -> StoredFile:
    original_name = sanitize_filename(file.filename or "")
    extension = Path(original_name).suffix.lower().lstrip(".")

    if (
        extension not in settings.allowed_extensions_set
        or extension not in ALLOWED_DOCUMENT_TYPES
    ):
        allowed = ", ".join(sorted(settings.allowed_extensions_set))
        raise UnsupportedFileType(f"Format non autorisé. Formats acceptés : {allowed}")

    upload_dir = Path(settings.upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)

    stored_name = f"{uuid4().hex}.{extension}"
    final_path = upload_dir / stored_name

    descriptor, temporary_name = tempfile.mkstemp(
        dir=upload_dir, prefix=".upload-", suffix=".tmp"
    )
    size = 0
    first_chunk = True

    try:
        with os.fdopen(descriptor, "wb") as output:
            while True:
                chunk = await file.read(1024 * 1024)
                if not chunk:
                    break

                if first_chunk:
                    _validate_magic(extension, chunk[:8192])
                    first_chunk = False

                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise FileTooLarge(
                        f"Fichier trop volumineux (maximum {settings.max_upload_mb} Mo)"
                    )
                output.write(chunk)

        if size == 0:
            raise EmptyFile("Le fichier est vide")

        os.replace(temporary_name, final_path)
    except Exception:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
        raise

    return StoredFile(
        original_name=original_name,
        stored_name=stored_name,
        content_type=ALLOWED_DOCUMENT_TYPES[extension],
        size=size,
    )


def safe_path(settings: Settings, stored_name: str) -> Path:
    upload_dir = Path(settings.upload_dir).resolve()
    candidate = (upload_dir / stored_name).resolve()
    if not candidate.is_relative_to(upload_dir):
        raise ValueError("Chemin de stockage invalide")
    return candidate


def delete_stored_file(settings: Settings, stored_name: str) -> None:
    try:
        safe_path(settings, stored_name).unlink()
    except (FileNotFoundError, ValueError):
        pass
