from fastapi.testclient import TestClient

from app.main import app


def test_search_response_includes_store_search_urls():
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01",
                "stores": ["tops", "bigc"],
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert data["storeSearchUrls"]["tops"] == "https://www.tops.co.th/th/search/chili%20sauce"
    assert data["storeSearchUrls"]["bigc"] == "https://www.bigc.co.th/search?q=chili%20sauce"
