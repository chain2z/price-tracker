import pytest

from app.adapters.lotus import LotusAdapter, title_from_product_url


def test_lotus_title_from_product_url_removes_item_code_and_formats_size():
    title = title_from_product_url(
        "https://www.lotuss.com/th/product/vaseline-skin-replenishing-healthy-moisturizing-body-wash-450ml-18375669"
    )
    assert title == "Vaseline Skin Replenishing Healthy Moisturizing Body Wash 450ml"


@pytest.mark.asyncio
async def test_lotus_sitemap_search_uses_cached_real_catalog(monkeypatch):
    adapter = LotusAdapter()

    async def fake_live_search(*args, **kwargs):
        return []

    async def fake_catalog():
        return [
            type(
                "Product",
                (),
                {
                    "title": "Vaseline Skin Replenishing Healthy Moisturizing Body Wash 450ml",
                    "product_url": "https://www.lotuss.com/th/product/vaseline-skin-replenishing-healthy-moisturizing-body-wash-450ml-18375669",
                    "last_modified": "2026-05-15",
                },
            )(),
            type(
                "Product",
                (),
                {
                    "title": "Jasmine Rice 5kg",
                    "product_url": "https://www.lotuss.com/th/product/jasmine-rice-5kg-12345678",
                    "last_modified": "2026-05-15",
                },
            )(),
        ]

    monkeypatch.setattr("app.adapters.lotus.scrape_search_page", fake_live_search)
    monkeypatch.setattr(adapter, "_catalog_products", fake_catalog)

    rows = await adapter.search_products("vaslene body washer cream")

    assert len(rows) == 1
    assert rows[0].title.startswith("Vaseline")
    assert rows[0].product_url.startswith("https://www.lotuss.com/th/product/")
    assert rows[0].current_price == 0
    assert rows[0].raw_payload["source"] == "lotus_product_sitemap"
