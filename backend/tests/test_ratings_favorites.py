from __future__ import annotations

import sqlite3

import pytest

from tests.helpers import assert_error, auth, login, register


def test_rating_requires_login(client, sample_movies):
    response = client.put("/api/movies/2/rating", json={"rating": 4})

    assert_error(response, 401, "UNAUTHENTICATED")


def test_rating_creates_then_overwrites_single_record(app, client, sample_movies):
    register(client, "alice")
    token = login(client, "alice")

    first = client.put(
        "/api/movies/2/rating", json={"rating": 3}, headers=auth(token)
    )
    second = client.put(
        "/api/movies/2/rating", json={"rating": 5}, headers=auth(token)
    )

    assert first.status_code == 200
    assert first.json() == {"itemId": 2, "rating": 3}
    assert second.status_code == 200
    assert second.json() == {"itemId": 2, "rating": 5}

    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        rows = connection.execute(
            "SELECT rating FROM ratings WHERE user_id = ? AND item_id = ?",
            (1000, 2),
        ).fetchall()
    finally:
        connection.close()
    assert rows == [(5,)]

    detail = client.get("/api/movies/2", headers=auth(token))
    assert detail.status_code == 200
    assert detail.json()["myRating"] == 5


@pytest.mark.parametrize("rating", [0, 6, "not-a-number"])
def test_rating_rejects_values_outside_1_to_5(client, sample_movies, rating):
    register(client, "alice")
    token = login(client, "alice")

    response = client.put(
        "/api/movies/2/rating", json={"rating": rating}, headers=auth(token)
    )

    assert_error(response, 400, "INVALID_RATING")


def test_rating_rejects_missing_movie(client, sample_movies):
    register(client, "alice")
    token = login(client, "alice")

    response = client.put(
        "/api/movies/999/rating", json={"rating": 4}, headers=auth(token)
    )

    assert_error(response, 404, "MOVIE_NOT_FOUND")


def test_favorite_and_unfavorite_are_idempotent(app, client, sample_movies):
    register(client, "alice")
    token = login(client, "alice")

    added = client.put("/api/movies/1/favorite", headers=auth(token))
    added_again = client.put("/api/movies/1/favorite", headers=auth(token))
    detail = client.get("/api/movies/1", headers=auth(token))
    removed = client.delete("/api/movies/1/favorite", headers=auth(token))
    removed_again = client.delete("/api/movies/1/favorite", headers=auth(token))

    assert added.status_code == 200
    assert added.json() == {"itemId": 1, "isFavorited": True}
    assert added_again.status_code == 200
    assert added_again.json() == {"itemId": 1, "isFavorited": True}
    assert detail.status_code == 200
    assert detail.json()["isFavorited"] is True
    assert removed.status_code == 200
    assert removed.json() == {"itemId": 1, "isFavorited": False}
    assert removed_again.status_code == 200
    assert removed_again.json() == {"itemId": 1, "isFavorited": False}

    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        count = connection.execute(
            "SELECT COUNT(*) FROM favorites WHERE user_id = ? AND item_id = ?",
            (1000, 1),
        ).fetchone()[0]
    finally:
        connection.close()
    assert count == 0


def test_favorite_requires_login(client, sample_movies):
    add = client.put("/api/movies/1/favorite")
    remove = client.delete("/api/movies/1/favorite")

    assert_error(add, 401, "UNAUTHENTICATED")
    assert_error(remove, 401, "UNAUTHENTICATED")


def test_favorite_missing_movie_returns_404(client, sample_movies):
    register(client, "alice")
    token = login(client, "alice")

    add = client.put("/api/movies/999/favorite", headers=auth(token))
    remove = client.delete("/api/movies/999/favorite", headers=auth(token))

    assert_error(add, 404, "MOVIE_NOT_FOUND")
    assert_error(remove, 404, "MOVIE_NOT_FOUND")


def test_favorites_list_requires_login(client, sample_movies):
    response = client.get("/api/me/favorites")

    assert_error(response, 401, "UNAUTHENTICATED")


def test_favorites_list_only_returns_current_users_favorites(client, sample_movies):
    register(client, "alice")
    register(client, "bobby")
    alice_token = login(client, "alice")
    bobby_token = login(client, "bobby")
    client.put("/api/movies/1/favorite", headers=auth(alice_token))
    client.put("/api/movies/2/favorite", headers=auth(bobby_token))

    response = client.get("/api/me/favorites", headers=auth(alice_token))

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "items": [
            {
                "itemId": 1,
                "title": "Alpha",
                "genres": ["Drama"],
                "releaseDate": "1994-01-01",
            }
        ],
        "page": 1,
        "pageSize": 20,
        "total": 1,
    }


def test_favorites_list_orders_by_favorite_time_descending(app, client, sample_movies):
    register(client, "alice")
    token = login(client, "alice")
    client.put("/api/movies/1/favorite", headers=auth(token))
    client.put("/api/movies/3/favorite", headers=auth(token))

    connection = sqlite3.connect(app.state.settings.database_path)
    try:
        connection.execute(
            "UPDATE favorites SET favorited_at = ? WHERE user_id = ? AND item_id = ?",
            ("2027-01-01T00:00:00Z", 1000, 1),
        )
        connection.execute(
            "UPDATE favorites SET favorited_at = ? WHERE user_id = ? AND item_id = ?",
            ("2027-01-02T00:00:00Z", 1000, 3),
        )
        connection.commit()
    finally:
        connection.close()

    response = client.get("/api/me/favorites", headers=auth(token))

    assert response.status_code == 200
    assert [movie["itemId"] for movie in response.json()["items"]] == [3, 1]
