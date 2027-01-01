from __future__ import annotations

from tests.helpers import assert_error, auth, login, register, seed_metric, seed_movies


def test_rating_distribution_counts_every_rating_and_includes_empty_buckets(
    client, sample_movies
):
    register(client, "alice")
    register(client, "bobby")
    alice_token = login(client, "alice")
    bobby_token = login(client, "bobby")
    ratings = [
        (alice_token, 1, 5),
        (alice_token, 2, 3),
        (bobby_token, 1, 4),
        (bobby_token, 2, 4),
        (bobby_token, 3, 2),
    ]
    for token, movie_id, value in ratings:
        response = client.put(
            f"/api/movies/{movie_id}/rating",
            json={"rating": value},
            headers=auth(token),
        )
        assert response.status_code == 200

    response = client.get("/api/dashboard/rating-distribution")

    assert response.status_code == 200
    assert response.json() == {
        "total": 5,
        "buckets": [
            {"rating": 1, "count": 0},
            {"rating": 2, "count": 1},
            {"rating": 3, "count": 1},
            {"rating": 4, "count": 2},
            {"rating": 5, "count": 1},
        ],
    }


def test_rating_distribution_with_no_ratings_returns_zero_buckets(client):
    response = client.get("/api/dashboard/rating-distribution")

    assert response.status_code == 200
    assert response.json() == {
        "total": 0,
        "buckets": [
            {"rating": 1, "count": 0},
            {"rating": 2, "count": 0},
            {"rating": 3, "count": 0},
            {"rating": 4, "count": 0},
            {"rating": 5, "count": 0},
        ],
    }


def test_genre_popularity_counts_each_genre_and_excludes_unknown(
    app, client, sample_movies
):
    seed_movies(
        app,
        [
            {
                "itemId": 4,
                "title": "Delta",
                "genres": ["unknown", "Drama"],
                "releaseDate": "1996-03-03",
            }
        ],
    )
    register(client, "alice")
    register(client, "bobby")
    alice_token = login(client, "alice")
    bobby_token = login(client, "bobby")
    ratings = [
        (alice_token, 1, 5),
        (alice_token, 2, 4),
        (alice_token, 4, 3),
        (bobby_token, 2, 4),
        (bobby_token, 3, 2),
    ]
    for token, movie_id, value in ratings:
        response = client.put(
            f"/api/movies/{movie_id}/rating",
            json={"rating": value},
            headers=auth(token),
        )
        assert response.status_code == 200

    response = client.get("/api/dashboard/genre-popularity")

    assert response.status_code == 200
    assert response.json() == {
        "genres": [
            {"genre": "Action", "count": 2},
            {"genre": "Drama", "count": 2},
            {"genre": "Sci-Fi", "count": 2},
            {"genre": "Comedy", "count": 1},
        ]
    }


def test_genre_popularity_with_no_ratings_returns_empty_list(client):
    response = client.get("/api/dashboard/genre-popularity")

    assert response.status_code == 200
    assert response.json() == {"genres": []}


def test_model_metrics_returns_configured_values_in_fixed_order(app, client):
    seed_metric(app, "SVD", 0.105, 0.056)
    seed_metric(app, "NCF", 0.12, 0.06)
    seed_metric(app, "ItemCF", 0.095, 0.048)

    response = client.get("/api/dashboard/model-metrics")

    assert response.status_code == 200
    assert response.json() == {
        "metrics": [
            {"algo": "ItemCF", "precisionAt10": 0.095, "recallAt10": 0.048},
            {"algo": "SVD", "precisionAt10": 0.105, "recallAt10": 0.056},
            {"algo": "NCF", "precisionAt10": 0.12, "recallAt10": 0.06},
        ]
    }


def test_model_metrics_without_data_returns_500_internal_error(client):
    response = client.get("/api/dashboard/model-metrics")

    assert_error(response, 500, "INTERNAL_ERROR")
