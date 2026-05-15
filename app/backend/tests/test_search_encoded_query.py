from fastapi.testclient import TestClient

from app.main import app


def test_search_accepts_url_encoded_thai_query_from_frontend():
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "%E0%B8%84%E0%B8%A3%E0%B8%B5%E0%B8%A1%E0%B8%AD%E0%B8%B2%E0%B8%9A%E0%B8%99%E0%B9%89%E0%B8%B3",
                "stores": ["lotus", "watsons", "bigc"],
            },
        )

    assert response.status_code == 200
    data = response.json()
    for store_results in data["resultsByStore"].values():
        assert all("กันแดด" not in item["title"] for item in store_results)
