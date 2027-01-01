from __future__ import annotations

import httpx

from tests.helpers import auth, login, register


class OkResponse:
    status_code = 200


class JsonResponse:
    status_code = 200

    def __init__(self, payload: dict):
        self._payload = payload

    def json(self) -> dict:
        return self._payload


def test_register_syncs_profile_to_algo_service(app, client, monkeypatch):
    calls: list[tuple[str, dict]] = []

    def fake_put(url, **kwargs):
        calls.append((url, kwargs))
        return OkResponse()

    monkeypatch.setattr("app.services.algo_sync.httpx.put", fake_put)

    register(client, "alice", "secret123", ["Sci-Fi", "Action"])

    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "http://127.0.0.1:9/internal/users/1000/profile"
    assert kwargs["json"] == {
        "preferredGenres": ["Sci-Fi", "Action"],
        "ratings": [],
    }
    assert kwargs["timeout"] == app.state.settings.algo_timeout_seconds


def test_rating_syncs_single_rating_to_algo_service(
    app, client, sample_movies, monkeypatch
):
    calls: list[tuple[str, dict]] = []

    def fake_put(url, **kwargs):
        calls.append((url, kwargs))
        return OkResponse()

    monkeypatch.setattr("app.services.algo_sync.httpx.put", fake_put)
    register(client, "alice")
    token = login(client, "alice")
    calls.clear()

    response = client.put(
        "/api/movies/2/rating", json={"rating": 4}, headers=auth(token)
    )

    assert response.status_code == 200
    assert len(calls) == 1
    url, kwargs = calls[0]
    assert url == "http://127.0.0.1:9/internal/users/1000/ratings/2"
    assert kwargs["json"] == {"rating": 4}
    assert kwargs["timeout"] == app.state.settings.algo_timeout_seconds


def test_register_and_rating_still_succeed_when_algo_sync_fails(
    client, sample_movies, monkeypatch
):
    def failing_put(url, **kwargs):
        raise httpx.ConnectError("algo service is down")

    monkeypatch.setattr("app.services.algo_sync.httpx.put", failing_put)

    user = register(client, "alice")
    token = login(client, "alice")
    response = client.put(
        "/api/movies/2/rating", json={"rating": 4}, headers=auth(token)
    )

    assert user["userId"] == 1000
    assert response.status_code == 200
    assert response.json() == {"itemId": 2, "rating": 4}


def test_recommendation_syncs_full_profile_before_calling_recommend(
    app, client, sample_movies, monkeypatch
):
    events: list[tuple[str, str, dict]] = []

    def fake_put(url, **kwargs):
        events.append(("PUT", url, kwargs))
        return OkResponse()

    def fake_get(url, **kwargs):
        events.append(("GET", url, kwargs))
        return JsonResponse(
            {
                "algo": "SVD",
                "items": [
                    {
                        "itemId": 2,
                        "title": "Beta",
                        "score": 0.8,
                        "reason": "因为你喜欢《Alpha》",
                    }
                ],
            }
        )

    monkeypatch.setattr("app.services.algo_sync.httpx.put", fake_put)
    monkeypatch.setattr("app.services.recommender.httpx.get", fake_get)
    register(client, "alice", "secret123", ["Drama"])
    token = login(client, "alice")
    rated = client.put(
        "/api/movies/1/rating", json={"rating": 5}, headers=auth(token)
    )
    assert rated.status_code == 200
    events.clear()

    response = client.get("/api/recommendations", headers=auth(token))

    assert response.status_code == 200
    assert response.json() == {
        "algo": "SVD",
        "items": [
            {
                "itemId": 2,
                "title": "Beta",
                "score": 0.8,
                "reason": "因为你喜欢《Alpha》",
            }
        ],
    }
    assert [event[0] for event in events] == ["PUT", "GET"]
    put_event = events[0]
    assert put_event[1] == "http://127.0.0.1:9/internal/users/1000/profile"
    assert put_event[2]["json"] == {
        "preferredGenres": ["Drama"],
        "ratings": [{"itemId": 1, "rating": 5}],
    }
    get_event = events[1]
    assert get_event[1] == "http://127.0.0.1:9/recommend"
    assert get_event[2]["params"] == {"userId": 1000, "size": 10}
    assert get_event[2]["timeout"] == app.state.settings.algo_timeout_seconds


def test_recommendation_falls_back_without_calling_algo_when_profile_sync_fails(
    client, sample_movies, monkeypatch
):
    calls = {"get": 0}

    def failing_put(url, **kwargs):
        raise httpx.ConnectError("algo service is down")

    def fake_get(url, **kwargs):
        calls["get"] += 1
        return JsonResponse({"algo": "SVD", "items": []})

    monkeypatch.setattr("app.services.algo_sync.httpx.put", failing_put)
    monkeypatch.setattr("app.services.recommender.httpx.get", fake_get)
    register(client, "alice")
    token = login(client, "alice")

    response = client.get("/api/recommendations", headers=auth(token))

    assert response.status_code == 200
    assert response.json()["algo"] == "MostPopular"
    assert response.json()["items"]
    assert calls["get"] == 0
