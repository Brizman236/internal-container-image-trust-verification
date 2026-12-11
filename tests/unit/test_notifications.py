"""Tests du service notifications et des jetons internes."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from service_notifications.main import create_app
from shared.auth import create_internal_token
from shared.config import Settings


def _headers(settings: Settings, user_id: str = "user-alice") -> dict[str, str]:
    token = create_internal_token(settings, user_id)
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def notifications_client(seeded: Settings):
    app = create_app(seeded)
    with TestClient(app) as client:
        yield client


def test_create_list_and_mark_read(
    notifications_client: TestClient, seeded: Settings
) -> None:
    response = notifications_client.post(
        "/internal/notifications",
        json={"title": "Test", "message": "Message de test"},
        headers=_headers(seeded),
    )
    assert response.status_code == 201, response.text
    notification = response.json()
    assert notification["is_read"] is False

    response = notifications_client.get("/api/notifications", headers=_headers(seeded))
    assert response.status_code == 200
    payload = response.json()
    assert payload["unread_count"] >= 1

    response = notifications_client.patch(
        f"/api/notifications/{notification['id']}/read", headers=_headers(seeded)
    )
    assert response.status_code == 200
    assert response.json()["is_read"] is True


def test_other_user_cannot_read_or_mark(
    notifications_client: TestClient, seeded: Settings
) -> None:
    response = notifications_client.post(
        "/internal/notifications",
        json={"title": "Privée", "message": "Pour Alice"},
        headers=_headers(seeded, "user-alice"),
    )
    notification_id = response.json()["id"]

    response = notifications_client.patch(
        f"/api/notifications/{notification_id}/read",
        headers=_headers(seeded, "user-bob"),
    )
    assert response.status_code == 404

    response = notifications_client.get(
        "/api/notifications", headers=_headers(seeded, "user-bob")
    )
    assert all(item["id"] != notification_id for item in response.json()["items"])


def test_missing_token_is_rejected(notifications_client: TestClient) -> None:
    response = notifications_client.get("/api/notifications")
    assert response.status_code == 401


def test_expired_token_is_rejected(
    notifications_client: TestClient, seeded: Settings
) -> None:
    token = create_internal_token(
        seeded,
        "user-alice",
        now=datetime.now(UTC) - timedelta(hours=1),
    )
    response = notifications_client.get(
        "/api/notifications", headers={"Authorization": f"Bearer {token}"}
    )
    assert response.status_code == 401


def test_invalid_payload_is_rejected(
    notifications_client: TestClient, seeded: Settings
) -> None:
    response = notifications_client.post(
        "/internal/notifications",
        json={"title": "", "message": ""},
        headers=_headers(seeded),
    )
    assert response.status_code == 422
