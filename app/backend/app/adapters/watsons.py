import asyncio
from typing import Any

import httpx

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import (
    SEARCH_USER_AGENT,
    SearchPageConfig,
    build_search_url,
    dedupe_candidates,
    scrape_search_page,
    select_top_candidates,
    walk_json_for_candidates,
)


WATSONS_API_SEARCH_URL = "https://api.watsons.co.th/api/v2/wtcth/products/search"
WATSONS_API_TIMEOUT_SECONDS = 4.0
WATSONS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="watsons",
    store_name="Watsons Thailand",
    url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
    source_label="watsons_playwright_search",
    product_link_selectors=('a[href*="/p/"]', 'a[href*="/product/"]'),
    scrolls=5,
    wait_ms=4_000,
    final_wait_ms=1_000,
    page_timeout_ms=70_000,
    max_raw_candidates=48,
    headless=False,
    timezone_id="Asia/Bangkok",
    extra_http_headers=(("Accept-Language", "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7"),),
    json_response_markers=("products/search",),
)


def _watsons_api_candidates(query: str, payload: dict[str, Any], limit: int) -> list[ProductCandidateRaw]:
    search_url = build_search_url(WATSONS_SEARCH_CONFIG.url_template, query)
    rows = walk_json_for_candidates(
        WATSONS_SEARCH_CONFIG,
        payload,
        "watsons_direct_api_search",
        search_url,
    )
    return select_top_candidates(query, dedupe_candidates(rows), limit=limit)


class WatsonsAdapter(StoreAdapter):
    slug = "watsons"
    name = "Watsons Thailand"

    async def _fetch_api_payload(self, query: str, limit: int) -> dict[str, Any]:
        headers = {
            "User-Agent": SEARCH_USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
            "Origin": "https://www.watsons.co.th",
            "Referer": build_search_url(WATSONS_SEARCH_CONFIG.url_template, query),
        }
        params = {
            "fields": "FULL",
            "query": query,
            "pageSize": max(limit * 6, 18),
            "sort": "mostRelevant",
            "useDefaultSearch": "false",
            "brandRedirect": "true",
            "ignoreSort": "false",
            "skipRedirect": "false",
            "lang": "th",
            "curr": "THB",
        }
        timeout = httpx.Timeout(WATSONS_API_TIMEOUT_SECONDS, connect=2.0)
        async with httpx.AsyncClient(timeout=timeout, verify=False, follow_redirects=True) as client:
            response = await client.get(WATSONS_API_SEARCH_URL, params=params, headers=headers)
            response.raise_for_status()
            return response.json()

    async def _search_api_products(self, query: str, limit: int) -> list[ProductCandidateRaw]:
        payload = await asyncio.wait_for(
            self._fetch_api_payload(query, limit),
            timeout=WATSONS_API_TIMEOUT_SECONDS + 1.0,
        )
        return _watsons_api_candidates(query, payload, limit)

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        result_limit = limit or 3
        try:
            api_rows = await self._search_api_products(query, result_limit)
            if api_rows:
                return api_rows
        except Exception:
            pass
        return await scrape_search_page(query, WATSONS_SEARCH_CONFIG, limit=result_limit)

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons price parsing is not implemented yet.")
