import asyncio
import os
import unicodedata

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import (
    SEARCH_USER_AGENT,
    SearchPageConfig,
    browser_search_query,
    build_search_url,
    dedupe_candidates,
    raw_search_item_to_candidate,
    scrape_search_page,
    select_top_candidates,
)


TOPS_PRODUCT_URL_PATTERN = r"https?://www\.tops\.co\.th/(?:th|en)/[^/?#]+-\d{8,}(?:[?#].*)?$"

TOPS_LOTUS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="tops",
    store_name="Tops Thailand",
    url_template="https://www.tops.co.th/th/search/{query}",
    source_label="tops_playwright_search",
    product_link_selectors=('a[href*="/th/"]', 'a[href*="/en/"]'),
    product_url_pattern=TOPS_PRODUCT_URL_PATTERN,
    scrolls=0,
    wait_ms=5_000,
    max_raw_candidates=36,
)

TOPS_WATSONS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="tops",
    store_name="Tops Thailand",
    url_template="https://www.tops.co.th/th/search/{query}",
    source_label="tops_playwright_search_network",
    product_link_selectors=('a[href*="/th/"]', 'a[href*="/en/"]'),
    product_url_pattern=TOPS_PRODUCT_URL_PATTERN,
    scrolls=0,
    wait_ms=5_000,
    final_wait_ms=1_000,
    page_timeout_ms=70_000,
    max_raw_candidates=48,
    headless=False,
    timezone_id="Asia/Bangkok",
    extra_http_headers=(("Accept-Language", "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7"),),
    json_response_markers=("_next/data", "product", "search"),
)

TOPS_THAI_FALLBACK_TERMS = (
    "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01",
    "\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d",
    "\u0e2a\u0e1a\u0e39\u0e48\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d",
    "\u0e2a\u0e33\u0e25\u0e35\u0e01\u0e49\u0e32\u0e19",
    "\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19",
)


def tops_search_queries(query: str) -> list[str]:
    primary = browser_search_query(query)
    variants = [primary]
    normalized_query = unicodedata.normalize("NFC", query).strip()
    for term in TOPS_THAI_FALLBACK_TERMS:
        if term in normalized_query and term != normalized_query and term not in variants:
            variants.append(term)
    return variants


def _scrape_tops_search_sync(query: str, limit: int, live_query_override: str | None = None) -> list[ProductCandidateRaw]:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    live_query = live_query_override or browser_search_query(query)
    search_url = build_search_url(TOPS_LOTUS_SEARCH_CONFIG.url_template, live_query)
    selector = ", ".join(TOPS_LOTUS_SEARCH_CONFIG.product_link_selectors)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 1400},
            locale="th-TH",
            user_agent=SEARCH_USER_AGENT,
        )
        page = context.new_page()
        try:
            response = page.goto(search_url, wait_until="domcontentloaded", timeout=70_000)
            status_code = response.status if response else None
            if status_code in {401, 403, 429}:
                raise AdapterNotImplementedError(f"Tops blocked browser search with status {status_code}.")
            try:
                page.wait_for_function(
                    """
                    ({ selector, productUrlPattern }) => {
                        const productRegex = new RegExp(productUrlPattern, "i");
                        return Array.from(document.querySelectorAll(selector)).some((anchor) => {
                            const href = anchor.href || anchor.getAttribute("href") || "";
                            return productRegex.test(href);
                        });
                    }
                    """,
                    arg={"selector": selector, "productUrlPattern": TOPS_PRODUCT_URL_PATTERN},
                    timeout=20_000,
                )
            except PlaywrightTimeoutError:
                return []

            raw_items = page.evaluate(
                """
                ({ selector, productUrlPattern, maxItems, searchUrl, liveQuery }) => {
                    function text(el) {
                        return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                    }
                    function pickCard(anchor) {
                        let current = anchor;
                        let best = anchor;
                        for (let i = 0; i < 8; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const value = text(current);
                            const links = current.querySelectorAll(selector).length;
                            if (value.length >= 10 && links >= 1) {
                                best = current;
                            }
                            if (/\\u0e3f|\\u0e1a\\u0e32\\u0e17/.test(value)) break;
                        }
                        return best;
                    }
                    const productRegex = new RegExp(productUrlPattern, "i");
                    const rows = [];
                    const seen = new Set();
                    for (const anchor of Array.from(document.querySelectorAll(selector))) {
                        const href = anchor.href || anchor.getAttribute("href") || "";
                        if (!href || seen.has(href) || !productRegex.test(href)) continue;
                        seen.add(href);
                        const card = pickCard(anchor);
                        const img = card.querySelector("img") || anchor.querySelector("img");
                        rows.push({
                            product_url: href,
                            image_url: img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "",
                            raw_name: text(anchor),
                            raw_text: text(card) || text(anchor),
                            search_url: searchUrl,
                            live_query: liveQuery,
                        });
                        if (rows.length >= maxItems) break;
                    }
                    return rows;
                }
                """,
                {
                    "selector": selector,
                    "productUrlPattern": TOPS_PRODUCT_URL_PATTERN,
                    "maxItems": TOPS_LOTUS_SEARCH_CONFIG.max_raw_candidates,
                    "searchUrl": search_url,
                    "liveQuery": live_query,
                },
            )
        finally:
            browser.close()

    candidates = [
        candidate
        for item in raw_items
        if (candidate := raw_search_item_to_candidate(TOPS_LOTUS_SEARCH_CONFIG, item))
    ]
    return select_top_candidates(query, dedupe_candidates(candidates), limit=limit)


async def scrape_tops_search(query: str, limit: int, live_query: str | None = None) -> list[ProductCandidateRaw]:
    return await asyncio.to_thread(_scrape_tops_search_sync, query, limit, live_query)


class TopsAdapter(StoreAdapter):
    slug = "tops"
    name = "Tops Thailand"

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        result_limit = limit or 3
        first_error: Exception | None = None
        for live_query in tops_search_queries(query):
            try:
                rows = await scrape_tops_search(query, result_limit, live_query=live_query)
                if rows:
                    return rows
            except Exception as exc:
                first_error = first_error or exc
        if os.getenv("PRICE_TRACKER_TOPS_SLOW_FALLBACK") != "true":
            return []

        for config in (TOPS_LOTUS_SEARCH_CONFIG, TOPS_WATSONS_SEARCH_CONFIG):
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
        raise AdapterNotImplementedError("Tops product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Tops price parsing is not implemented yet.")
