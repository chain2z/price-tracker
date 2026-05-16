import pytest

from app.adapters import FallbackStoreAdapter
from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import (
    SearchPageConfig,
    browser_search_query,
    build_search_url,
    raw_search_item_to_candidate,
    walk_json_for_candidates,
    select_top_candidates,
)


def _candidate(title: str, price: float = 99) -> ProductCandidateRaw:
    return ProductCandidateRaw(
        store_slug="lotus",
        store_name="Lotus's",
        title=title,
        product_url=f"https://example.test/{title.replace(' ', '-')}",
        current_price=price,
    )


def test_search_url_builders_encode_spaces_as_percent_20():
    assert build_search_url("https://www.lotuss.com/th/search/{query}?sort=relevance:DESC", "vaseline body wash") == (
        "https://www.lotuss.com/th/search/vaseline%20body%20wash?sort=relevance:DESC"
    )
    assert build_search_url("https://www.bigc.co.th/search?q={query}", "vaseline body wash") == (
        "https://www.bigc.co.th/search?q=vaseline%20body%20wash"
    )
    assert build_search_url(
        "https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
        "vaseline body wash",
    ) == "https://www.watsons.co.th/th/search?text=vaseline%20body%20wash&useDefaultSearch=false&brandRedirect=true"


def test_browser_search_query_translates_thai_body_wash_intent():
    assert browser_search_query("ครีมอาบน้ำ") == "body wash"
    assert browser_search_query("วาสลีน ครีมอาบน้ำ") == "vaseline body wash"


def test_raw_search_item_maps_to_product_candidate():
    config = SearchPageConfig(
        store_slug="bigc",
        store_name="Big C Thailand",
        url_template="https://www.bigc.co.th/search?q={query}",
        source_label="bigc_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.bigc.co.th/product/vaseline-body-wash-450ml",
            "image_url": "https://img.example.test/product.jpg",
            "raw_name": "Vaseline Body Wash 450ml",
            "raw_text": "Vaseline Body Wash 450ml ฿129.00 ฿159.00",
            "search_url": "https://www.bigc.co.th/search?q=vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Body Wash 450ml"
    assert row.current_price == 129
    assert row.original_price == 159
    assert row.size_text == "450ml"
    assert row.raw_payload["source"] == "bigc_playwright_search"


def test_watsons_json_product_maps_to_candidate_with_price_and_url():
    config = SearchPageConfig(
        store_slug="watsons",
        store_name="Watsons Thailand",
        url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
        source_label="watsons_playwright_search",
    )

    rows = walk_json_for_candidates(
        config,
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
        "api-fetch:test",
        "https://www.watsons.co.th/th/search?text=vaseline",
    )

    assert len(rows) == 1
    assert rows[0].store_slug == "watsons"
    assert rows[0].title == "Vaseline Gluta-Hya Serum Burst Body Wash 450ml"
    assert rows[0].product_url == "https://www.watsons.co.th/th/p/BP_123456"
    assert rows[0].current_price == 199
    assert rows[0].original_price == 259
    assert rows[0].brand == "Vaseline"


def test_select_top_candidates_returns_at_most_three_relevant_rows():
    rows = select_top_candidates(
        "vaseline body wash",
        [
            _candidate("Jasmine Rice 5kg"),
            _candidate("Vaseline Body Wash 450ml", 129),
            _candidate("Vaseline Healthy White Bodywash 450ml", 119),
            _candidate("Vaseline Body Cream 250ml", 159),
            _candidate("Vaseline Lotion 400ml", 189),
        ],
        limit=3,
    )

    assert len(rows) == 3
    assert all("Vaseline" in row.title for row in rows)


def test_thai_body_wash_query_prefers_shower_products_not_sunscreen():
    rows = select_top_candidates(
        "ครีมอาบน้ำ",
        [
            _candidate("Biore UV Aqua Rich Sunscreen 50g", 299),
            _candidate("Vaseline Body Wash Gluta-Hya 425ml", 179),
            _candidate("สบู่เหลวอาบน้ำ 450ml", 99),
            _candidate("Nivea Body Lotion 400ml", 189),
        ],
        limit=3,
    )

    assert rows
    assert all("Sunscreen" not in row.title for row in rows)
    assert rows[0].title in {"Vaseline Body Wash Gluta-Hya 425ml", "สบู่เหลวอาบน้ำ 450ml"}


def test_matching_uses_scraper_context_without_polluting_display_title():
    rows = select_top_candidates(
        "ครีมอาบน้ำ",
        [
            _candidate("Biore UV Aqua Rich Sunscreen 50g", 299),
            ProductCandidateRaw(
                store_slug="lotus",
                store_name="Lotus's",
                title="วาสลีน เฮลธี้ไบรท์400มล.ถุงเติม 1+1",
                product_url="https://www.lotuss.com/th/product/52468916",
                current_price=129,
                raw_payload={"matching_text": "วาสลีน เฮลธี้ไบรท์ body wash ครีมอาบน้ำ 400ml"},
            ),
        ],
        limit=3,
    )

    assert len(rows) == 1
    assert rows[0].title == "วาสลีน เฮลธี้ไบรท์400มล.ถุงเติม 1+1"


@pytest.mark.asyncio
async def test_fallback_adapter_uses_mock_rows_when_real_store_is_blocked():
    class BlockedAdapter(StoreAdapter):
        slug = "watsons"
        name = "Watsons Thailand"

        async def search_products(
            self,
            query: str,
            category: str | None = None,
            location: LocationContext | None = None,
            limit: int | None = None,
        ):
            raise AdapterNotImplementedError("blocked")

        async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None):
            return None

        async def fetch_price(self, product_url: str, location: LocationContext | None = None):
            return None

    class FallbackAdapter(BlockedAdapter):
        async def search_products(
            self,
            query: str,
            category: str | None = None,
            location: LocationContext | None = None,
            limit: int | None = None,
        ):
            return [_candidate("Vaseline Body Wash 450ml")]

    adapter = FallbackStoreAdapter(BlockedAdapter(), FallbackAdapter())

    rows = await adapter.search_products("vaseline body wash")

    assert len(rows) == 1
    assert rows[0].raw_payload["fallback_source"] == "mock"
    assert "blocked" in rows[0].raw_payload["real_adapter_issue"]
