from __future__ import annotations

import httpx
import pytest

from tests.helpers import assert_error, auth, login, register


class FakeResponse:
    def __init__(self, payload: dict):
        self.status_code = 200
        self._payload = payload

    def json(self) -> dict:
        return self._payload


class OkResponse:
    status_code = 200


def test_recommendations_requires_login(client, sample_movies):
    response = client.get("/api/recommendations")

    assert_error(response, 401, "UNAUTHENTICATED")


@pytest.mark.parametrize("size", [0, 51])
def test_recommendations_rejects_invalid_size(client, sample_movies, size):
    register(client, "alice")
    token = login(client, "alice")

    response = client.get(
        "/api/recommendations", params={"size": size}, headers=auth(token)
    )

    assert_error(response, 400, "INVALID_ARGUMENT")


def test_recommendations_uses_algo_service_and_sanitizes_items(
    app, client, sample_movies, monkeypatch
):
    register(client, "alice")
    token = login(client, "alice")
    rated = client.put(
        "/api/movies/1/rating", json={"rating": 5}, headers=auth(token)
    )
    assert rated.status_code == 200

    payload = {
        "algo": "SVD",
        "items": [
            {
                "itemId": 1,
                "title": "Wrong Title",
                "score": 0.99,
                "reason": "已经评分的电影",
            },
            {
                "itemId": 2,
                "title": "Wrong Beta Title",
                "score": 0.80,
                "reason": "因为你喜欢《Alpha》",
            },
            {
                "itemId": 2,
                "title": "Duplicate",
                "score": 0.70,
                "reason": "重复项",
            },
            {
                "itemId": 999,
                "title": "Unknown movie",
                "score": 0.75,
                "reason": "数据库不存在的电影",
            },
            {
                "itemId": 3,
                "title": "Wrong Gamma Title",
                "score": 0.60,
                "reason": "热门推荐",
            },
        ],
    }
    calls: dict = {}

    def fake_get(url, **kwargs):
        calls["url"] = url
        calls.update(kwargs)
        return FakeResponse(payload)

    monkeypatch.setattr(
        "app.services.algo_sync.httpx.put", lambda url, **kwargs: OkResponse()
    )
    monkeypatch.setattr("app.services.recommender.httpx.get", fake_get)

    response = client.get(
        "/api/recommendations", params={"size": 2}, headers=auth(token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["algo"] == "SVD"
    assert [item["itemId"] for item in body["items"]] == [2, 3]
    assert body["items"][0] == {
        "itemId": 2,
        "title": "Beta",
        "score": 0.8,
        "reason": "因为你喜欢《Alpha》",
    }
    assert body["items"][1] == {
        "itemId": 3,
        "title": "Gamma",
        "score": 0.6,
        "reason": "热门推荐",
    }
    assert calls["url"] == "http://127.0.0.1:9/recommend"
    assert calls["params"] == {"userId": 1000, "size": 2}
    assert calls["timeout"] == app.state.settings.algo_timeout_seconds


def test_recommendations_falls_back_to_most_popular_when_service_fails(
    client, sample_movies, monkeypatch
):
    register(client, "alice")
    register(client, "bobby")
    alice_token = login(client, "alice")
    bobby_token = login(client, "bobby")
    for movie_id, rating in [(1, 5), (3, 2)]:
        response = client.put(
            f"/api/movies/{movie_id}/rating",
            json={"rating": rating},
            headers=auth(bobby_token),
        )
        assert response.status_code == 200
    alice_rated = client.put(
        "/api/movies/2/rating", json={"rating": 5}, headers=auth(alice_token)
    )
    assert alice_rated.status_code == 200

    def fake_get(url, **kwargs):
        raise httpx.ConnectError("algo service is down")

    monkeypatch.setattr(
        "app.services.algo_sync.httpx.put", lambda url, **kwargs: OkResponse()
    )
    monkeypatch.setattr("app.services.recommender.httpx.get", fake_get)

    response = client.get("/api/recommendations", headers=auth(alice_token))

    assert response.status_code == 200
    body = response.json()
    assert body["algo"] == "MostPopular"
    assert [item["itemId"] for item in body["items"]] == [1, 3]
    assert all(
        set(item) == {"itemId", "title", "score", "reason"}
        for item in body["items"]
    )
    assert all(0 <= item["score"] <= 1 for item in body["items"])
    assert [item["score"] for item in body["items"]] == sorted(
        [item["score"] for item in body["items"]], reverse=True
    )
    assert all(item["reason"].strip() for item in body["items"])
    assert all(item["itemId"] != 2 for item in body["items"])


def test_recommendations_falls_back_when_algo_payload_is_invalid(
    client, sample_movies, monkeypatch
):
    register(client, "alice")
    token = login(client, "alice")

    def fake_get(url, **kwargs):
        return FakeResponse(
            {
                "algo": "SVD",
                "items": [
                    {
                        "itemId": "2",
                        "title": "Beta",
                        "score": "not-a-number",
                        "reason": "",
                    }
                ],
            }
        )

    monkeypatch.setattr(
        "app.services.algo_sync.httpx.put", lambda url, **kwargs: OkResponse()
    )
    monkeypatch.setattr("app.services.recommender.httpx.get", fake_get)

    response = client.get("/api/recommendations", headers=auth(token))

    assert response.status_code == 200
    assert response.json()["algo"] == "MostPopular"
