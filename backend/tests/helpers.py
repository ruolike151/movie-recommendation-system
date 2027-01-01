from __future__ import annotations

import json
import sqlite3
from typing import Any


def register(
    client: Any,
    username: str = "alice",
    password: str = "secret123",
    preferred: list[str] | None = None,
) -> dict:
    payload: dict[str, Any] = {"username": username, "password": password}
    if preferred is not None:
        payload["preferredGenres"] = preferred
    response = client.post("/api/auth/register", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def login(client: Any, username: str = "alice", password: str = "secret123") -> str:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )
    assert response.status_code == 200, response.text
    return response.json()["token"]


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def assert_error(response: Any, status_code: int, code: str) -> None:
    assert response.status_code == status_code, response.text
    body = response.json()
    assert body["code"] == code
    assert isinstance(body.get("message"), str) and body["message"]


def seed_movies(app: Any, movies: list[dict[str, Any]]) -> None:
    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        for movie in movies:
            connection.execute(
                "INSERT INTO movies (item_id, title, genres, release_date) "
                "VALUES (?, ?, ?, ?)",
                (
                    movie["itemId"],
                    movie["title"],
                    json.dumps(movie.get("genres", [])),
                    movie.get("releaseDate"),
                ),
            )
        connection.commit()
    finally:
        connection.close()


def seed_rating(
    app: Any, user_id: int, item_id: int, rating: int, updated_at: str = "2027-01-01T00:00:00Z"
) -> None:
    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        connection.execute(
            "INSERT INTO ratings (user_id, item_id, rating, updated_at) VALUES (?, ?, ?, ?)",
            (user_id, item_id, rating, updated_at),
        )
        connection.commit()
    finally:
        connection.close()


def seed_metric(app: Any, algo: str, precision_at_10: float, recall_at_10: float) -> None:
    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        connection.execute(
            "INSERT OR REPLACE INTO model_metrics (algo, precision_at_10, recall_at_10) "
            "VALUES (?, ?, ?)",
            (algo, precision_at_10, recall_at_10),
        )
        connection.commit()
    finally:
        connection.close()
