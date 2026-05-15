from fastapi.testclient import TestClient

from app.main import app


def test_search_ignores_category_filter_for_all_product_results():
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "ข้าวหอมมะลิ 5kg",
                "category": "skincare",
                "stores": ["lotus", "watsons", "bigc"],
            },
        )
    assert response.status_code == 200
    data = response.json()
    for store_results in data["resultsByStore"].values():
        assert any("ข้าวหอมมะลิ" in item["title"] for item in store_results)
