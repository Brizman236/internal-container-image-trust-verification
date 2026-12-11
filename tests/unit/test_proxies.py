"""Tests du proxy requests et de la dégradation contrôlée."""

from __future__ import annotations

import httpx
from fastapi.testclient import TestClient

from service_requests.main import create_app
from shared.config import Settings
from tests.conftest import auth_headers, login


def test_documents_proxy_lists_and_downloads(seeded: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/internal/notifications":
            return httpx.Response(201, json={})
        if request.url.path == "/api/documents" and request.method == "GET":
            return httpx.Response(
                200,
                json={
                    "items": [
                        {
                            "id": "doc-1",
                            "original_name": "note.txt",
                            "content_type": "text/plain",
                            "size": 5,
                            "created_at": "2026-01-01T00:00:00+00:00",
                        }
                    ]
                },
            )
        if request.url.path == "/api/documents/doc-1/download":
            return httpx.Response(
                200,
                stream=httpx.ByteStream(b"hello"),
                headers={
                    "content-type": "text/plain",
                    "content-disposition": 'attachment; filename="note.txt"',
                },
            )
        if request.url.path == "/api/notifications" and request.method == "GET":
            return httpx.Response(200, json={"items": [], "unread_count": 0})
        return httpx.Response(404, json={"detail": "Non simulé"})

    app = create_app(seeded, transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        login(client)
        response = client.get("/api/documents")
        assert response.status_code == 200
        assert response.json()["items"][0]["id"] == "doc-1"

        response = client.get("/api/documents/doc-1/download")
        assert response.status_code == 200
        assert response.content == b"hello"
        assert "attachment" in response.headers["content-disposition"]


def test_documents_unavailable_returns_503(seeded: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/internal/notifications":
            return httpx.Response(201, json={})
        raise httpx.ConnectError("service down", request=request)

    app = create_app(seeded, transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        login(client)
        response = client.get("/api/documents")
        assert response.status_code == 503


def test_notification_failure_does_not_break_request_creation(seeded: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("notifications down", request=request)

    app = create_app(seeded, transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        csrf_token = login(client)
        response = client.post(
            "/api/requests",
            json={
                "title": "Demande malgré notifications HS",
                "type": "civil_status",
                "description": "La demande doit être créée malgré l'échec des notifications.",
            },
            headers=auth_headers(csrf_token),
        )
        assert response.status_code == 201


def test_documents_upstream_error_returns_502(seeded: Settings) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/documents" and request.method == "GET":
            return httpx.Response(500, text="internal error")
        return httpx.Response(201, json={})

    app = create_app(seeded, transport=httpx.MockTransport(handler))
    with TestClient(app) as client:
        login(client)
        response = client.get("/api/documents")
        assert response.status_code == 502
