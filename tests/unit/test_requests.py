"""Tests des demandes et de l'isolation entre utilisateurs."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, login


def _create_request(client: TestClient, csrf_token: str, title: str = "Demande de test") -> dict:
    response = client.post(
        "/api/requests",
        json={
            "title": title,
            "type": "civil_status",
            "description": "Description suffisamment longue pour être valide.",
        },
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_create_list_and_detail(client: TestClient) -> None:
    csrf_token = login(client)
    created = _create_request(client, csrf_token, "Demande de test unitaire")
    assert created["status"] == "submitted"
    assert created["status_label"] == "Soumise"
    assert created["type_label"] == "État civil"

    response = client.get("/api/requests")
    assert response.status_code == 200
    items = response.json()["items"]
    assert any(item["id"] == created["id"] for item in items)

    response = client.get(f"/api/requests/{created['id']}")
    assert response.status_code == 200
    assert response.json()["title"] == "Demande de test unitaire"


def test_status_transitions_and_invalid_transition(client: TestClient) -> None:
    csrf_token = login(client)
    created = _create_request(client, csrf_token, "Demande avec statut")

    response = client.patch(
        f"/api/requests/{created['id']}/status",
        json={"status": "in_progress"},
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "in_progress"

    response = client.patch(
        f"/api/requests/{created['id']}/status",
        json={"status": "submitted"},
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 409

    response = client.patch(
        f"/api/requests/{created['id']}/status",
        json={"status": "processed"},
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "processed"

    response = client.patch(
        f"/api/requests/{created['id']}/status",
        json={"status": "rejected"},
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 409


def test_invalid_type_is_rejected(client: TestClient) -> None:
    csrf_token = login(client)
    response = client.post(
        "/api/requests",
        json={
            "title": "Type invalide",
            "type": "inconnu",
            "description": "Cette demande utilise un type qui n'existe pas.",
        },
        headers=auth_headers(csrf_token),
    )
    assert response.status_code == 422


def test_dashboard_counts(client: TestClient) -> None:
    login(client)
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    payload = response.json()
    assert payload["counts"]["submitted"]["count"] >= 1
    assert payload["total"] >= 3


def test_user_cannot_read_or_modify_another_users_request(client: TestClient) -> None:
    csrf_token = login(client)
    created = _create_request(client, csrf_token, "Demande privée d'Alice")

    client.post("/api/auth/logout", headers=auth_headers(csrf_token))
    login(client, "bob")

    response = client.get(f"/api/requests/{created['id']}")
    assert response.status_code == 404

    bob_csrf = login(client, "bob")
    response = client.patch(
        f"/api/requests/{created['id']}/status",
        json={"status": "in_progress"},
        headers=auth_headers(bob_csrf),
    )
    assert response.status_code == 404
