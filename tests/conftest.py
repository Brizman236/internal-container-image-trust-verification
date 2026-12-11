"""Fixtures communes aux tests."""

from __future__ import annotations

from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

from scripts.init_db import init_all
from scripts.seed import seed
from shared.config import Settings


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        _env_file=None,
        database_path=tmp_path / "test.db",
        upload_dir=tmp_path / "uploads",
        internal_jwt_secret="unit-test-secret-0123456789-abcdefghijklmnop",
        demo_password="Demo123!",
        session_ttl_hours=1,
        cookie_secure=False,
        max_upload_mb=1,
        http_timeout_seconds=2.0,
        log_level="WARNING",
    )


@pytest.fixture
def initialized(settings: Settings) -> Settings:
    init_all(settings)
    return settings


@pytest.fixture
def seeded(initialized: Settings) -> Settings:
    seed(initialized)
    return initialized


def _success_transport() -> httpx.MockTransport:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/internal/notifications":
            return httpx.Response(
                201,
                json={
                    "id": "notification-test",
                    "title": "Test",
                    "message": "Test",
                    "is_read": False,
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
            )
        if request.url.path == "/api/documents" and request.method == "GET":
            return httpx.Response(200, json={"items": []})
        if request.url.path == "/api/documents" and request.method == "POST":
            return httpx.Response(
                201,
                json={
                    "id": "document-test",
                    "original_name": "test.txt",
                    "content_type": "text/plain",
                    "size": 5,
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
            )
        if request.url.path == "/api/notifications" and request.method == "GET":
            return httpx.Response(200, json={"items": [], "unread_count": 0})
        if request.url.path.startswith("/api/notifications/") and request.method == "PATCH":
            return httpx.Response(
                200,
                json={
                    "id": "notification-test",
                    "title": "Test",
                    "message": "Test",
                    "is_read": True,
                    "created_at": "2026-01-01T00:00:00+00:00",
                },
            )
        return httpx.Response(404, json={"detail": "Non simulé"})

    return httpx.MockTransport(handler)


@pytest.fixture
def downstream_transport() -> httpx.MockTransport:
    return _success_transport()


@pytest.fixture
def requests_app(seeded: Settings, downstream_transport: httpx.MockTransport):
    from service_requests.main import create_app

    return create_app(seeded, transport=downstream_transport)


@pytest.fixture
def client(requests_app):
    with TestClient(requests_app) as test_client:
        yield test_client


def login(client: TestClient, username: str = "alice") -> str:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "Demo123!"},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def auth_headers(csrf_token: str) -> dict[str, str]:
    return {"X-CSRF-Token": csrf_token}
