from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SearchPageConfig, scrape_search_page


BIGC_SEARCH_CONFIG = SearchPageConfig(
    store_slug="bigc",
    store_name="Big C Thailand",
    url_template="https://www.bigc.co.th/search?q={query}",
    source_label="bigc_playwright_search",
    product_link_selectors=('a[href*="/product/"]',),
    scrolls=3,
    wait_ms=5_000,
    max_raw_candidates=24,
)


class BigCAdapter(StoreAdapter):
    slug = "bigc"
    name = "Big C Thailand"

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        return await scrape_search_page(query, BIGC_SEARCH_CONFIG, limit=limit or 3)

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C price parsing is not implemented yet.")
