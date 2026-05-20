import pytest

from app.adapters.lotus import LotusAdapter, _lotus_api_candidate, title_from_product_url


def test_lotus_title_from_product_url_removes_item_code_and_formats_size():
    title = title_from_product_url(
        "https://www.lotuss.com/th/product/vaseline-skin-replenishing-healthy-moisturizing-body-wash-450ml-18375669"
    )
    assert title == "Vaseline Skin Replenishing Healthy Moisturizing Body Wash 450ml"


def test_lotus_api_candidate_maps_price_image_and_stock():
    row = {
        "name": "Salz Fresh Japanese Mint Toothpaste 160g x 2 Tubes",
        "sku": "4967569",
        "urlKey": "salz-fresh-japanese-mint-toothpaste-160g-x-2-tubes-4967569",
        "thumbnail": {"url": "https://assets.lotuss.com/toothpaste.jpg"},
        "stockStatus": "IN_STOCK",
        "stockOnHand": 8,
        "priceRange": {
            "minimumPrice": {
                "finalPrice": {"value": 99},
                "regularPrice": {"value": 129},
                "loyaltyMemberPrice": {"value": 89},
            }
        },
    }

    candidate = _lotus_api_candidate(row)

    assert candidate is not None
    assert candidate.current_price == 99
    assert candidate.original_price == 129
    assert candidate.member_price == 89
    assert candidate.image_url == "https://assets.lotuss.com/toothpaste.jpg"
    assert candidate.availability == "in_stock"
    assert candidate.product_url == "https://www.lotuss.com/th/product/salz-fresh-japanese-mint-toothpaste-160g-x-2-tubes-4967569"
    assert candidate.raw_payload["source"] == "lotus_mobile_bff_search"


def test_lotus_api_candidate_uses_per_weight_price_for_weighted_items():
    row = {
        "name": "CP Chicken Breast per kg",
        "urlKey": "cp-chicken-breast-per-kg-1234567",
        "sellingType": "weight",
        "finalPricePerUOW": 69,
        "regularPricePerUOW": 86,
        "priceRange": {
            "minimumPrice": {
                "finalPrice": {"value": 13.8},
                "regularPrice": {"value": 17.2},
            }
        },
    }

    candidate = _lotus_api_candidate(row)

    assert candidate is not None
    assert candidate.current_price == 69
    assert candidate.original_price == 86
    assert candidate.raw_payload["price_basis"] == "per_unit_of_weight"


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
    monkeypatch.setattr(adapter, "_search_api_products", fake_live_search)
    monkeypatch.setattr(adapter, "_catalog_products", fake_catalog)

    rows = await adapter.search_products("vaslene body washer cream")

    assert len(rows) == 1
    assert rows[0].title.startswith("Vaseline")
    assert rows[0].product_url.startswith("https://www.lotuss.com/th/product/")
    assert rows[0].current_price == 0
    assert rows[0].raw_payload["source"] == "lotus_product_sitemap"
