"""Tests du service documents : validation, stockage et isolation."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from service_documents.main import create_app
from shared.auth import create_internal_token
from shared.config import Settings


def _headers(settings: Settings, user_id: str = "user-alice") -> dict[str, str]:
    token = create_internal_token(settings, user_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def documents_app(settings: Settings, seeded: Settings, downstream_transport: httpx.MockTransport):
    return create_app(seeded, transport=downstream_transport)


@pytest.fixture
def documents_client(documents_app):
    with TestClient(documents_app) as client:
        yield client


def test_upload_list_and_download(documents_client: TestClient, seeded: Settings) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("note.txt", b"Contenu de demonstration", "text/plain")},
        headers=_headers(seeded),
    )
    assert response.status_code == 201, response.text
    document = response.json()
    assert document["original_name"] == "note.txt"
    assert document["content_type"] == "text/plain"
    assert document["size"] == len(b"Contenu de demonstration")

    response = documents_client.get("/api/documents", headers=_headers(seeded))
    assert response.status_code == 200
    assert any(item["id"] == document["id"] for item in response.json()["items"])

    response = documents_client.get(
        f"/api/documents/{document['id']}/download", headers=_headers(seeded)
    )
    assert response.status_code == 200
    assert response.content == b"Contenu de demonstration"
    assert "attachment" in response.headers["content-disposition"]


def test_upload_requires_internal_token(documents_client: TestClient) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert response.status_code == 401


def test_invalid_extension_is_rejected(documents_client: TestClient, seeded: Settings) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("script.exe", b"MZ", "application/octet-stream")},
        headers=_headers(seeded),
    )
    assert response.status_code == 415


def test_content_must_match_extension(documents_client: TestClient, seeded: Settings) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("faux.pdf", b"pas un pdf", "application/pdf")},
        headers=_headers(seeded),
    )
    assert response.status_code == 415


def test_file_too_large_is_rejected(documents_client: TestClient, seeded: Settings) -> None:
    content = b"a" * (seeded.max_upload_bytes + 1)
    response = documents_client.post(
        "/api/documents",
        files={"file": ("gros.txt", content, "text/plain")},
        headers=_headers(seeded),
    )
    assert response.status_code == 413


def test_empty_file_is_rejected(documents_client: TestClient, seeded: Settings) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("vide.txt", b"", "text/plain")},
        headers=_headers(seeded),
    )
    assert response.status_code == 422


def test_other_user_cannot_access_document(documents_client: TestClient, seeded: Settings) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("prive.txt", b"secret", "text/plain")},
        headers=_headers(seeded, "user-alice"),
    )
    document_id = response.json()["id"]

    response = documents_client.get(
        f"/api/documents/{document_id}/download", headers=_headers(seeded, "user-bob")
    )
    assert response.status_code == 404

    response = documents_client.get(
        f"/api/documents/{document_id}", headers=_headers(seeded, "user-bob")
    )
    assert response.status_code == 404


def test_path_traversal_filename_is_sanitized(
    documents_client: TestClient, seeded: Settings
) -> None:
    response = documents_client.post(
        "/api/documents",
        files={"file": ("../../evil.txt", b"contenu", "text/plain")},
        headers=_headers(seeded),
    )
    assert response.status_code == 201
    document = response.json()
    assert document["original_name"] == "evil.txt"
    assert ".." not in document["original_name"]

    upload_dir = Path(seeded.upload_dir)
    stored_files = [path.name for path in upload_dir.iterdir() if path.is_file()]
    assert all(".." not in name for name in stored_files)


def test_notification_failure_does_not_break_upload(settings: Settings, seeded: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("notifications indisponibles", request=request)

    app = create_app(seeded, transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        response = client.post(
            "/api/documents",
            files={"file": ("note.txt", b"hello", "text/plain")},
            headers=_headers(seeded),
        )
    assert response.status_code == 201
