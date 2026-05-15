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


def test_search_vaseline_returns_vaseline_not_unrelated_products():
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "วาสลีน",
                "stores": ["lotus", "watsons", "bigc"],
            },
        )
    assert response.status_code == 200
    data = response.json()
    for store_results in data["resultsByStore"].values():
        assert store_results
        assert all("วาสลีน" in item["title"] for item in store_results)
        assert all("ข้าว" not in item["title"] and "คอลเกต" not in item["title"] for item in store_results)


def test_search_vaseline_body_washer_typo_returns_body_care_products():
    with TestClient(app) as client:
        response = client.post(
            "/api/search",
            json={
                "query": "vaslene body washer cream",
                "stores": ["lotus", "watsons", "bigc"],
            },
        )
    assert response.status_code == 200
    data = response.json()
    for store_results in data["resultsByStore"].values():
        titles = [item["title"].lower() for item in store_results]
        assert any("body wash" in title for title in titles)
        assert any("body cream" in title for title in titles)
        assert all("ข้าว" not in title and "คอลเกต" not in title for title in titles)
