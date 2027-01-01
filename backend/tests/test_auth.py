from __future__ import annotations

import sqlite3

import pytest

from tests.helpers import assert_error, auth, login, register


def test_health_returns_up(client):
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "UP"}


def test_register_assigns_user_ids_from_1000(client):
    first = register(client, "Alice", "secret123", ["Sci-Fi", "Action"])
    second = register(client, "bobby", "secret456")

    assert first == {
        "userId": 1000,
        "username": "alice",
        "preferredGenres": ["Sci-Fi", "Action"],
    }
    assert second["userId"] == 1001
    assert second["preferredGenres"] == []
    assert "password" not in first


def test_register_rejects_duplicate_username_case_insensitively(client):
    register(client, "Alice")

    response = client.post(
        "/api/auth/register", json={"username": "ALICE", "password": "secret123"}
    )

    assert_error(response, 409, "USERNAME_TAKEN")


@pytest.mark.parametrize("username", ["ab", "a" * 21, "bad name", "bad-name", "中文"])
def test_register_rejects_invalid_username(client, username):
    response = client.post(
        "/api/auth/register", json={"username": username, "password": "secret123"}
    )

    assert_error(response, 400, "INVALID_ARGUMENT")


@pytest.mark.parametrize("password", ["12345", "x" * 65])
def test_register_rejects_invalid_password_length(client, password):
    response = client.post(
        "/api/auth/register", json={"username": "alice", "password": password}
    )

    assert_error(response, 400, "INVALID_ARGUMENT")


def test_register_rejects_invalid_preferred_genre(client):
    response = client.post(
        "/api/auth/register",
        json={
            "username": "alice",
            "password": "secret123",
            "preferredGenres": ["NotAGenre"],
        },
    )

    assert_error(response, 400, "INVALID_ARGUMENT")


def test_register_deduplicates_preferred_genres(client):
    data = register(
        client, "alice", "secret123", ["Sci-Fi", "Action", "Sci-Fi"]
    )

    assert data["preferredGenres"] == ["Sci-Fi", "Action"]


def test_password_is_not_stored_in_plaintext(app, client):
    register(client, "alice", "secret123")

    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        stored = connection.execute(
            "SELECT password_hash FROM users WHERE username = ?", ("alice",)
        ).fetchone()[0]
    finally:
        connection.close()

    assert stored != "secret123"
    assert stored.startswith("pbkdf2_sha256$")


def test_login_returns_token_and_user(client):
    register(client, "Alice", "secret123", ["Comedy"])

    response = client.post(
        "/api/auth/login", json={"username": "ALICE", "password": "secret123"}
    )

    assert response.status_code == 200
    body = response.json()
    assert isinstance(body["token"], str) and body["token"]
    assert body["expiresIn"] == 3600
    assert body["user"] == {
        "userId": 1000,
        "username": "alice",
        "preferredGenres": ["Comedy"],
    }
    assert "password" not in body["user"]


@pytest.mark.parametrize(
    ("username", "password"),
    [("alice", "wrong-password"), ("nobody", "secret123")],
)
def test_login_rejects_bad_credentials(client, username, password):
    register(client, "alice")

    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )

    assert_error(response, 401, "INVALID_CREDENTIALS")


def test_me_requires_a_valid_bearer_token(client):
    register(client, "alice", "secret123", ["Drama"])

    missing = client.get("/api/auth/me")
    invalid = client.get("/api/auth/me", headers=auth("not-a-token"))
    wrong_scheme = client.get(
        "/api/auth/me", headers={"Authorization": "Basic abcdef"}
    )

    assert_error(missing, 401, "UNAUTHENTICATED")
    assert_error(invalid, 401, "UNAUTHENTICATED")
    assert_error(wrong_scheme, 401, "UNAUTHENTICATED")


def test_me_returns_current_user(client):
    register(client, "alice", "secret123", ["Drama"])
    token = login(client, "alice", "secret123")

    response = client.get("/api/auth/me", headers=auth(token))

    assert response.status_code == 200
    assert response.json() == {
        "userId": 1000,
        "username": "alice",
        "preferredGenres": ["Drama"],
    }


@pytest.mark.parametrize(
    "token",
    [
        "a.b.c",
        "e30.e30.invalid",
        "!!!.???.***",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMDAwIn0",
    ],
)
def test_me_rejects_malformed_tokens_with_401(client, token):
    response = client.get("/api/auth/me", headers=auth(token))

    assert_error(response, 401, "UNAUTHENTICATED")


def test_validation_errors_use_the_documented_error_format(client):
    response = client.post("/api/auth/register", json={"username": "alice"})

    assert_error(response, 400, "INVALID_ARGUMENT")
