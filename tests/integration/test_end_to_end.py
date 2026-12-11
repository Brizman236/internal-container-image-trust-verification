"""Tests d'intégration avec les trois services lancés réellement."""

from __future__ import annotations

import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4

import httpx
import pytest

from scripts.init_db import init_all
from scripts.seed import seed
from shared.config import Settings

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _read_logs(logs: list[Path]) -> str:
    content = []
    for path in logs:
        if path.exists():
            content.append(f"--- {path.name} ---\n{path.read_text(errors='replace')}")
    return "\n".join(content)


def _wait_for_health(
    urls: list[str],
    processes: list[subprocess.Popen],
    logs: list[Path],
) -> None:
    deadline = time.time() + 25
    for url in urls:
        while time.time() < deadline:
            for process in processes:
                if process.poll() is not None:
                    raise RuntimeError(
                        "Un service s'est arrêté au démarrage.\n" + _read_logs(logs)
                    )
            try:
                response = httpx.get(f"{url}/health", timeout=1.0)
                if response.status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            time.sleep(0.2)
        else:
            raise RuntimeError(
                f"Le service {url} n'a pas démarré.\n" + _read_logs(logs)
            )


@pytest.fixture(scope="module")
def services(tmp_path_factory) -> Iterator[dict]:
    tmp = tmp_path_factory.mktemp("integration")
    settings = Settings(
        _env_file=None,
        database_path=tmp / "integration.db",
        upload_dir=tmp / "uploads",
        internal_jwt_secret="integration-secret-0123456789-abcdefghijklmnop",
        demo_password="Demo123!",
        session_ttl_hours=1,
        cookie_secure=False,
        max_upload_mb=2,
        http_timeout_seconds=5.0,
        log_level="WARNING",
    )
    init_all(settings)
    seed(settings)

    ports = [_free_port() for _ in range(3)]
    urls = [f"http://127.0.0.1:{port}" for port in ports]
    definitions = [
        ("requests", "service_requests.main:create_app", ports[0]),
        ("documents", "service_documents.main:create_app", ports[1]),
        ("notifications", "service_notifications.main:create_app", ports[2]),
    ]

    environment = os.environ.copy()
    environment.update(
        {
            "DATABASE_PATH": str(settings.database_path),
            "UPLOAD_DIR": str(settings.upload_dir),
            "INTERNAL_JWT_SECRET": settings.internal_jwt_secret,
            "DEMO_PASSWORD": settings.demo_password,
            "SESSION_TTL_HOURS": str(settings.session_ttl_hours),
            "COOKIE_SECURE": "false",
            "MAX_UPLOAD_MB": str(settings.max_upload_mb),
            "HTTP_TIMEOUT_SECONDS": str(settings.http_timeout_seconds),
            "REQUESTS_SERVICE_URL": urls[0],
            "DOCUMENTS_SERVICE_URL": urls[1],
            "NOTIFICATIONS_SERVICE_URL": urls[2],
            "LOG_LEVEL": "WARNING",
            "PYTHONPATH": str(PROJECT_ROOT),
        }
    )

    log_dir = tmp / "logs"
    log_dir.mkdir()
    processes: list[subprocess.Popen] = []
    logs: list[Path] = []
    handles = []

    for name, target, port in definitions:
        log_path = log_dir / f"{name}.log"
        handle = log_path.open("w", encoding="utf-8")
        handles.append(handle)
        logs.append(log_path)
        command = [
            sys.executable,
            "-m",
            "uvicorn",
            target,
            "--factory",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ]
        processes.append(
            subprocess.Popen(
                command,
                cwd=PROJECT_ROOT,
                env=environment,
                stdout=handle,
                stderr=subprocess.STDOUT,
                text=True,
            )
        )

    try:
        _wait_for_health(urls, processes, logs)
        yield {
            "requests": urls[0],
            "documents": urls[1],
            "notifications": urls[2],
            "settings": settings,
        }
    finally:
        for process in processes:
            if process.poll() is None:
                process.terminate()
        for process in processes:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        for handle in handles:
            handle.close()


def _client(base_url: str) -> httpx.Client:
    return httpx.Client(base_url=base_url, timeout=10.0, follow_redirects=False)


def _login(client: httpx.Client, username: str) -> str:
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": "Demo123!"},
    )
    assert response.status_code == 200, response.text
    return response.json()["csrf_token"]


def _headers(csrf_token: str) -> dict[str, str]:
    return {"X-CSRF-Token": csrf_token}


def test_all_services_are_healthy(services: dict) -> None:
    for name in ("requests", "documents", "notifications"):
        response = httpx.get(f"{services[name]}/health", timeout=5.0)
        assert response.status_code == 200
        assert response.json()["status"] == "ok"


def test_full_user_flow_and_rest_integration(services: dict) -> None:
    requests_url = services["requests"]
    unique_title = f"Demande intégration {uuid4().hex[:8]}"

    with _client(requests_url) as alice:
        response = alice.get("/", follow_redirects=False)
        assert response.status_code == 302

        csrf_token = _login(alice, "alice")
        response = alice.get("/")
        assert response.status_code == 200
        assert "Alice Martin" in response.text

        response = alice.post(
            "/api/requests",
            json={
                "title": unique_title,
                "type": "civil_status",
                "description": "Demande créée par le test d'intégration de bout en bout.",
            },
            headers=_headers(csrf_token),
        )
        assert response.status_code == 201, response.text
        created = response.json()

        response = alice.get("/api/notifications")
        assert response.status_code == 200
        notifications = response.json()["items"]
        assert any(unique_title in item["message"] for item in notifications)

        response = alice.post(
            "/api/documents",
            files={"file": ("integration.txt", b"contenu integration", "text/plain")},
            headers=_headers(csrf_token),
        )
        assert response.status_code == 201, response.text
        document = response.json()

        response = alice.get("/api/documents")
        assert response.status_code == 200
        assert any(item["id"] == document["id"] for item in response.json()["items"])

        response = alice.get(f"/api/documents/{document['id']}/download")
        assert response.status_code == 200
        assert response.content == b"contenu integration"

        response = alice.get("/api/notifications")
        notifications = response.json()["items"]
        assert any(
            "Document déposé" in item["title"] for item in notifications
        )

        response = alice.patch(
            f"/api/requests/{created['id']}/status",
            json={"status": "in_progress"},
            headers=_headers(csrf_token),
        )
        assert response.status_code == 200
        assert response.json()["status"] == "in_progress"

        response = alice.get("/api/notifications")
        notifications = response.json()["items"]
        assert any(
            "Statut de demande mis à jour" in item["title"] for item in notifications
        )

        unread = next(item for item in notifications if not item["is_read"])
        response = alice.patch(
            f"/api/notifications/{unread['id']}/read",
            headers=_headers(csrf_token),
        )
        assert response.status_code == 200
        assert response.json()["is_read"] is True

        response = alice.post("/api/auth/logout", headers=_headers(csrf_token))
        assert response.status_code == 204
        assert alice.get("/api/requests").status_code == 401


def test_user_isolation_across_services(services: dict) -> None:
    requests_url = services["requests"]
    unique_title = f"Demande privée {uuid4().hex[:8]}"

    with _client(requests_url) as alice:
        alice_csrf = _login(alice, "alice")
        response = alice.post(
            "/api/requests",
            json={
                "title": unique_title,
                "type": "tax",
                "description": "Cette demande ne doit jamais être visible par Bob.",
            },
            headers=_headers(alice_csrf),
        )
        request_id = response.json()["id"]

        response = alice.post(
            "/api/documents",
            files={"file": ("prive.txt", b"secret alice", "text/plain")},
            headers=_headers(alice_csrf),
        )
        document_id = response.json()["id"]

        response = alice.get("/api/notifications")
        notification_id = response.json()["items"][0]["id"]

    with _client(requests_url) as bob:
        bob_csrf = _login(bob, "bob")

        assert bob.get(f"/api/requests/{request_id}").status_code == 404
        assert bob.get(f"/api/documents/{document_id}/download").status_code == 404
        assert (
            bob.patch(
                f"/api/notifications/{notification_id}/read",
                headers=_headers(bob_csrf),
            ).status_code
            == 404
        )
        assert all(
            item["id"] != notification_id
            for item in bob.get("/api/notifications").json()["items"]
        )
