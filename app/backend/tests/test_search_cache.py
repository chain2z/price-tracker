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
