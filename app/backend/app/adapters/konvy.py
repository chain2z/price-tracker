from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SearchPageConfig, scrape_search_page


KONVY_PRODUCT_URL_PATTERN = r"https?://www\.konvy\.com/[^/?#]+/[^/?#]+-\d+\.html(?:[?#].*)?$"

KONVY_LOTUS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="konvy",
    store_name="Konvy",
    url_template="https://www.konvy.com/list/?title={query}",
    source_label="konvy_playwright_search",
    product_link_selectors=('a[href*=".html"]',),
    product_url_pattern=KONVY_PRODUCT_URL_PATTERN,
    scrolls=3,
    wait_ms=5_000,
    max_raw_candidates=36,
)

KONVY_WATSONS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="konvy",
    store_name="Konvy",
    url_template="https://www.konvy.com/list/?title={query}",
    source_label="konvy_playwright_search_network",
    product_link_selectors=('a[href*=".html"]',),
    product_url_pattern=KONVY_PRODUCT_URL_PATTERN,
    scrolls=5,
    wait_ms=5_000,
    final_wait_ms=1_000,
    page_timeout_ms=70_000,
    max_raw_candidates=48,
    headless=False,
    timezone_id="Asia/Bangkok",
    extra_http_headers=(("Accept-Language", "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7"),),
    json_response_markers=("list", "product", "search"),
)


class KonvyAdapter(StoreAdapter):
    slug = "konvy"
    name = "Konvy"

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        result_limit = limit or 3
        first_error: Exception | None = None
        for config in (KONVY_LOTUS_SEARCH_CONFIG, KONVY_WATSONS_SEARCH_CONFIG):
            try:
                rows = await scrape_search_page(query, config, limit=result_limit)
            except Exception as exc:
                first_error = first_error or exc
                continue
            if rows:
                return rows
        if first_error:
            raise first_error
        return []

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Konvy product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Konvy price parsing is not implemented yet.")
