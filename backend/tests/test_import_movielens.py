from __future__ import annotations

import json
import sqlite3

from fastapi.testclient import TestClient

from app.config import Settings
from app.constants import ML_GENRE_COLUMNS
from app.main import create_app
from scripts.import_movielens import import_movielens


def _item_line(item_id: int, title: str, date: str, genres: list[str]) -> str:
    flags = ["0"] * 19
    for genre in genres:
        flags[ML_GENRE_COLUMNS.index(genre)] = "1"
    return "|".join([str(item_id), title, date, "", "http://example.com", *flags])


def _write_fixture(ml_dir):
    ml_dir.mkdir()
    items = [
        _item_line(1, "Toy Story (1995)", "01-Jan-1995", ["Animation", "Children's", "Comedy"]),
        _item_line(2, "Shawshank Redemption, The (1994)", "14-Oct-1994", ["Drama"]),
        _item_line(3, "Mystery Movie (2000)", "", ["unknown"]),
    ]
    (ml_dir / "u.item").write_text("\n".join(items) + "\n", encoding="latin-1")
    ratings = [
        "1\t1\t5\t881250949",
        "1\t2\t4\t881250949",
        "2\t1\t3\t881250949",
    ]
    (ml_dir / "u.data").write_text("\n".join(ratings) + "\n", encoding="latin-1")


def test_import_movielens_populates_movies_users_and_ratings(tmp_path):
    ml_dir = tmp_path / "ml-100k"
    _write_fixture(ml_dir)
    db_path = tmp_path / "app.db"

    result = import_movielens(ml_dir, db_path)

    assert result == {"movies": 3, "users": 2, "ratings": 3}

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    try:
        movies = {
            row["item_id"]: row
            for row in connection.execute(
                "SELECT item_id, title, genres, release_date FROM movies"
            ).fetchall()
        }
        users = connection.execute(
            "SELECT user_id, username, password_hash FROM users ORDER BY user_id"
        ).fetchall()
        ratings = connection.execute(
            "SELECT user_id, item_id, rating FROM ratings ORDER BY user_id, item_id"
        ).fetchall()
    finally:
        connection.close()

    assert movies[1]["title"] == "Toy Story"
    assert json.loads(movies[1]["genres"]) == ["Animation", "Children's", "Comedy"]
    assert movies[1]["release_date"] == "1995-01-01"
    assert movies[2]["title"] == "The Shawshank Redemption"
    assert movies[2]["release_date"] == "1994-10-14"
    assert json.loads(movies[2]["genres"]) == ["Drama"]
    assert movies[3]["title"] == "Mystery Movie"
    assert json.loads(movies[3]["genres"]) == []
    assert movies[3]["release_date"] is None

    assert [(row["user_id"], row["username"], row["password_hash"]) for row in users] == [
        (1, "dataset_1", None),
        (2, "dataset_2", None),
    ]
    assert [
        (row["user_id"], row["item_id"], row["rating"]) for row in ratings
    ] == [(1, 1, 5), (1, 2, 4), (2, 1, 3)]


def test_online_registration_after_import_still_starts_at_1000(tmp_path):
    ml_dir = tmp_path / "ml-100k"
    _write_fixture(ml_dir)
    db_path = tmp_path / "app.db"
    import_movielens(ml_dir, db_path)
    settings = Settings(
        database_path=db_path,
        secret_key="test-secret",
        token_ttl_seconds=3600,
        algo_service_url="http://127.0.0.1:9",
        algo_timeout_seconds=0.2,
        cors_origins=("http://localhost:5173",),
    )

    with TestClient(create_app(settings)) as client:
        response = client.post(
            "/api/auth/register",
            json={"username": "alice", "password": "secret123"},
        )

    assert response.status_code == 201, response.text
    assert response.json()["userId"] == 1000
