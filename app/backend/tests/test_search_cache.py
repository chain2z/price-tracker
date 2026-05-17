from fastapi.testclient import TestClient

from app.main import app
from app.services.search_service import _SEARCH_CACHE


def test_search_cache_stores_only_top_three_results_per_store():
    _SEARCH_CACHE.clear()
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "vaslene body washer cream",
                "stores": ["lotus", "watsons", "bigc"],
            },
        )

    assert response.status_code == 200
    assert len(_SEARCH_CACHE) == 1
    cached_response = next(iter(_SEARCH_CACHE.values())).response
    for rows in cached_response.resultsByStore.values():
        assert len(rows) <= 3


def test_search_cache_respects_requested_top_k():
    _SEARCH_CACHE.clear()
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "vaseline body wash",
                "stores": ["lotus", "watsons", "bigc"],
                "topK": 5,
            },
        )

    assert response.status_code == 200
    assert len(_SEARCH_CACHE) == 1
    cached_response = next(iter(_SEARCH_CACHE.values())).response
    for rows in cached_response.resultsByStore.values():
        assert len(rows) <= 5


def test_search_cache_keys_include_top_k():
    _SEARCH_CACHE.clear()
    payload = {
        "query": "vaseline body wash",
        "stores": ["lotus", "watsons", "bigc"],
    }
    with TestClient(app) as client:
        assert client.post("/api/search", json={**payload, "topK": 3}).status_code == 200
        assert client.post("/api/search", json={**payload, "topK": 5}).status_code == 200

    assert len(_SEARCH_CACHE) == 2


def test_search_cache_clear_endpoint_removes_cached_entries():
    _SEARCH_CACHE.clear()
    with TestClient(app) as client:
        assert client.post(
            "/api/search",
            json={
                "query": "vaseline body wash",
                "stores": ["lotus", "watsons", "bigc"],
                "topK": 3,
            },
        ).status_code == 200
        assert len(_SEARCH_CACHE) == 1

        response = client.post("/api/search/cache/clear")

    assert response.status_code == 200
    assert response.json() == {"ok": True, "cleared": 1}
    assert len(_SEARCH_CACHE) == 0
