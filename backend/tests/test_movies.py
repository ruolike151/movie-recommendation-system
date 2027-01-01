from __future__ import annotations

import pytest

from tests.helpers import assert_error, auth, login, register


def test_movie_list_is_public_and_paginates(client, sample_movies):
    first_page = client.get("/api/movies", params={"page": 1, "pageSize": 2})
    second_page = client.get("/api/movies", params={"page": 2, "pageSize": 2})

    assert first_page.status_code == 200
    body = first_page.json()
    assert body["page"] == 1
    assert body["pageSize"] == 2
    assert body["total"] == 3
    assert [movie["itemId"] for movie in body["items"]] == [1, 2]
    assert body["items"][0] == {
        "itemId": 1,
        "title": "Alpha",
        "genres": ["Drama"],
        "releaseDate": "1994-01-01",
    }

    assert second_page.status_code == 200
    second_body = second_page.json()
    assert second_body["page"] == 2
    assert second_body["total"] == 3
    assert [movie["itemId"] for movie in second_body["items"]] == [3]
    assert second_body["items"][0]["releaseDate"] is None


def test_movie_list_searches_titles_case_insensitively(client, sample_movies):
    response = client.get("/api/movies", params={"keyword": "bEtA"})

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    assert [movie["itemId"] for movie in body["items"]] == [2]


def test_movie_list_filters_by_exact_genre(client, sample_movies):
    action = client.get("/api/movies", params={"genre": "Action"})
    sci_fi = client.get("/api/movies", params={"genre": "Sci-Fi"})
    no_match = client.get("/api/movies", params={"genre": "Horror"})

    assert action.status_code == 200
    assert [movie["itemId"] for movie in action.json()["items"]] == [2]
    assert sci_fi.status_code == 200
    assert [movie["itemId"] for movie in sci_fi.json()["items"]] == [2]
    assert no_match.status_code == 200
    assert no_match.json()["items"] == []
    assert no_match.json()["total"] == 0


def test_movie_list_combines_keyword_and_genre(client, sample_movies):
    response = client.get(
        "/api/movies", params={"keyword": "a", "genre": "Comedy"}
    )

    assert response.status_code == 200
    assert [movie["itemId"] for movie in response.json()["items"]] == [3]


@pytest.mark.parametrize(
    "params",
    [
        {"page": 0},
        {"pageSize": 0},
        {"pageSize": 101},
        {"genre": "NotAGenre"},
    ],
)
def test_movie_list_rejects_invalid_arguments(client, sample_movies, params):
    response = client.get("/api/movies", params=params)

    assert_error(response, 400, "INVALID_ARGUMENT")


def test_movie_detail_as_guest_returns_null_rating_and_not_favorited(
    client, sample_movies
):
    response = client.get("/api/movies/2")

    assert response.status_code == 200
    assert response.json() == {
        "itemId": 2,
        "title": "Beta",
        "genres": ["Action", "Sci-Fi"],
        "releaseDate": "1995-02-02",
        "myRating": None,
        "isFavorited": False,
    }


def test_movie_detail_with_invalid_token_returns_401(client, sample_movies):
    response = client.get("/api/movies/2", headers=auth("bad-token"))

    assert_error(response, 401, "UNAUTHENTICATED")


def test_movie_detail_missing_returns_404(client, sample_movies):
    response = client.get("/api/movies/999")

    assert_error(response, 404, "MOVIE_NOT_FOUND")
