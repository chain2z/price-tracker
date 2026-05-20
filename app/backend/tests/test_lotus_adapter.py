import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.lotus import LotusAdapter, _lotus_api_candidate, _lotus_keyword_candidates, title_from_product_url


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


@pytest.mark.asyncio
async def test_lotus_search_retries_normalized_api_query_before_live_scrape(monkeypatch):
    adapter = LotusAdapter()
    api_queries: list[str] = []

    async def fake_api_search(query: str, limit: int):
        api_queries.append(query)
        if query == "biore sunscreen 50g":
            return [
                ProductCandidateRaw(
                    store_slug="lotus",
                    store_name="Lotus's",
                    title="Biore UV Aqua Rich Sunscreen 50g",
                    product_url="https://www.lotuss.com/th/product/biore-uv-aqua-rich-sunscreen-50g",
                    current_price=299,
                    raw_payload={"source": "lotus_mobile_bff_search"},
                )
            ]
        return []

    async def fail_live_search(*args, **kwargs):
        raise AssertionError("Lotus live scraping should not run after normalized API results")

    monkeypatch.setattr(adapter, "_search_api_products", fake_api_search)
    monkeypatch.setattr("app.adapters.lotus.scrape_search_page", fail_live_search)

    rows = await adapter.search_products("\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23 50g")

    assert api_queries == [
        "\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23 50g",
        "sunscreen biore 50g",
        "biore sunscreen 50g",
    ]
    assert rows[0].title == "Biore UV Aqua Rich Sunscreen 50g"
    assert rows[0].raw_payload["source"] == "lotus_mobile_bff_search"


def test_lotus_keyword_candidates_extracts_sku_and_slug():
    url = "https://www.lotuss.com/th/product/salz-fresh-japanese-mint-toothpaste-160g-x-2-tubes-4967569"
    queries = _lotus_keyword_candidates(url)
    assert queries[0] == "4967569"
    assert "salz fresh japanese mint toothpaste 160g x 2 tubes 4967569" in queries


@pytest.mark.asyncio
async def test_lotus_fetch_product_detail_returns_live_match(monkeypatch):
    adapter = LotusAdapter()
    target_url = "https://www.lotuss.com/th/product/salz-fresh-japanese-mint-toothpaste-160g-x-2-tubes-4967569"

    async def fake_api_search(query: str, limit: int):
        return [
            ProductCandidateRaw(
                store_slug="lotus",
                store_name="Lotus's",
                title="Salz Fresh Japanese Mint Toothpaste 160g x 2",
                product_url=target_url,
                current_price=89,
            )
        ]

    monkeypatch.setattr(adapter, "_search_api_products", fake_api_search)

    candidate = await adapter.fetch_product_detail(target_url)
    assert candidate is not None
    assert candidate.current_price == 89
    assert candidate.product_url == target_url
