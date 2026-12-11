"""Tests d'authentification, de session et de CSRF."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import auth_headers, login


def test_login_page_is_public(client: TestClient) -> None:
    response = client.get("/login")
    assert response.status_code == 200
    assert "login-form" in response.text


def test_anonymous_pages_redirect_to_login(client: TestClient) -> None:
    for path in ("/", "/requests", "/requests/new", "/documents", "/notifications"):
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 302, path
        assert response.headers["location"] == "/login"


def test_anonymous_api_returns_401(client: TestClient) -> None:
    response = client.get("/api/requests")
    assert response.status_code == 401


def test_login_and_me(client: TestClient) -> None:
    csrf_token = login(client)
    assert csrf_token

    response = client.get("/api/auth/me")
    assert response.status_code == 200
    payload = response.json()
    assert payload["user"]["username"] == "alice"
    assert payload["csrf_token"] == csrf_token

    response = client.get("/")
    assert response.status_code == 200
    assert "Alice Martin" in response.text


def test_login_with_bad_password_returns_generic_401(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "alice", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Identifiants invalides"


def test_login_with_unknown_user_returns_generic_401(client: TestClient) -> None:
    response = client.post(
        "/api/auth/login",
        json={"username": "unknown", "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Identifiants invalides"


def test_mutation_requires_csrf(client: TestClient) -> None:
    login(client)
    response = client.post(
        "/api/requests",
        json={
            "title": "Demande sans CSRF",
            "type": "civil_status",
            "description": "Cette requête doit être refusée par le contrôle CSRF.",
        },
    )
    assert response.status_code == 403


def test_logout_invalidates_session(client: TestClient) -> None:
    csrf_token = login(client)
    response = client.post("/api/auth/logout", headers=auth_headers(csrf_token))
    assert response.status_code == 204

    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_security_headers_present(client: TestClient) -> None:
    response = client.get("/login")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert "default-src 'self'" in response.headers["content-security-policy"]
