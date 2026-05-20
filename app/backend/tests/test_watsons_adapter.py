import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.watsons import WatsonsAdapter, _watsons_api_candidates


def test_watsons_api_candidates_map_products_to_ranked_rows():
    rows = _watsons_api_candidates(
        "vaseline body wash",
        {
            "products": [
                {
                    "name": "Vaseline Gluta-Hya Serum Burst Body Wash 450ml",
                    "code": "BP_123456",
                    "price": {"formattedValue": "฿199.00", "value": 199},
                    "wasPrice": {"formattedValue": "฿259.00"},
                    "brand": {"name": "Vaseline"},
                    "images": [{"url": "/medias/product.jpg"}],
                }
            ]
        },
        limit=3,
    )

    assert len(rows) == 1
    assert rows[0].title == "Vaseline Gluta-Hya Serum Burst Body Wash 450ml"
    assert rows[0].product_url == "https://www.watsons.co.th/th/p/BP_123456"
    assert rows[0].current_price == 199
    assert rows[0].original_price == 259
    assert rows[0].raw_payload["source"] == "watsons_direct_api_search"


@pytest.mark.asyncio
async def test_watsons_falls_back_to_playwright_when_api_fails(monkeypatch):
    adapter = WatsonsAdapter()

    async def fail_api(*args, **kwargs):
        raise TimeoutError("direct API timed out")

    async def fake_playwright_search(*args, **kwargs):
        return [
            ProductCandidateRaw(
                store_slug="watsons",
                store_name="Watsons Thailand",
                title="Fallback product",
                product_url="https://www.watsons.co.th/th/p/BP_999999",
                current_price=99,
            )
        ]

    monkeypatch.setattr(adapter, "_search_api_products", fail_api)
    monkeypatch.setattr("app.adapters.watsons.scrape_search_page", fake_playwright_search)

    rows = await adapter.search_products("vaseline body wash", limit=3)

    assert len(rows) == 1
    assert rows[0].title == "Fallback product"
