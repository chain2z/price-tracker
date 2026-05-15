from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SearchPageConfig, scrape_search_page


WATSONS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="watsons",
    store_name="Watsons Thailand",
    url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
    source_label="watsons_playwright_search",
    product_link_selectors=('a[href*="/p/"]', 'a[href*="/product/"]'),
    scrolls=2,
    wait_ms=5_000,
    max_raw_candidates=24,
)


class WatsonsAdapter(StoreAdapter):
    slug = "watsons"
    name = "Watsons Thailand"

    async def search_products(self, query: str, category: str | None = None, location: LocationContext | None = None) -> list[ProductCandidateRaw]:
        return await scrape_search_page(query, WATSONS_SEARCH_CONFIG, limit=3)

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons price parsing is not implemented yet.")
