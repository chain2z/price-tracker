import asyncio
import os
import re
import unicodedata
from typing import Any

import httpx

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
    url_friendly_query,
)
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand


TOPS_PRODUCT_URL_PATTERN = r"https?://www\.tops\.co\.th/(?:th|en)/[^/?#]+-\d{8,}(?:[?#].*)?$"
TOPS_SITE_ORIGIN = "https://www.tops.co.th"
TOPS_ASSET_ORIGIN = "https://assets.tops.co.th"
TOPS_HTML_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Upgrade-Insecure-Requests": "1",
}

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


def extract_tops_build_id(html: str) -> str | None:
    for pattern in (r'"buildId"\s*:\s*"([^"]+)"', r"/_next/data/([^/]+)/"):
        match = re.search(pattern, html)
        if match:
            return match.group(1)
    return None


def _tops_image_url(value: Any) -> str | None:
    if isinstance(value, list):
        for item in value:
            image = _tops_image_url(item)
            if image:
                return image
        return None
    if isinstance(value, dict):
        for key in ("url", "src", "imageUrl", "pimImage"):
            image = _tops_image_url(value.get(key))
            if image:
                return image
        return None
    if not isinstance(value, str) or not value.strip():
        return None
    image = value.strip()
    if image.startswith("//"):
        return f"https:{image}"
    if image.startswith(("http://", "https://")):
        return image
    if image.startswith("/"):
        return f"{TOPS_ASSET_ORIGIN}{image}"
    return f"{TOPS_ASSET_ORIGIN}/{image}"


def _tops_product_url(product: dict[str, Any]) -> str:
    for key in ("productUrl", "url", "href"):
        value = product.get(key)
        if isinstance(value, str) and value.strip():
            url = value.strip()
            if url.startswith(("http://", "https://")):
                return url
            return f"{TOPS_SITE_ORIGIN}/{url.lstrip('/')}"
    slug = product.get("slugName") or product.get("slug")
    if isinstance(slug, str) and slug.strip():
        return f"{TOPS_SITE_ORIGIN}/th/{slug.strip().lstrip('/')}"
    sku = product.get("sku") or product.get("prCode") or product.get("id")
    if sku:
        return f"{TOPS_SITE_ORIGIN}/th/search/{sku}"
    return f"{TOPS_SITE_ORIGIN}/th"


def _tops_next_candidate(product: dict[str, Any]) -> ProductCandidateRaw | None:
    title = str(product.get("name") or product.get("nameEN") or product.get("title") or "").strip()
    if not title:
        return None
    current_price = parse_price(product.get("price") or product.get("sellingPrice") or product.get("finalPrice"))
    if current_price is None:
        return None

    original_price = parse_price(product.get("originalPrice") or product.get("wasPrice") or product.get("basePrice"))
    stock_available = parse_price(product.get("stockAvail"))
    brand_value = product.get("brand")
    brand = brand_value.get("name") if isinstance(brand_value, dict) else brand_value
    name_en = str(product.get("nameEN") or "").strip()
    sku = product.get("sku") or product.get("prCode") or product.get("id")
    parsed_size = parse_size(f"{title} {name_en}")
    image_url = (
        _tops_image_url(product.get("pimImage"))
        or _tops_image_url(product.get("image"))
        or _tops_image_url(product.get("images"))
    )

    return ProductCandidateRaw(
        store_slug="tops",
        store_name="Tops Thailand",
        title=title[:220],
        product_url=_tops_product_url(product),
        current_price=current_price,
        brand=str(brand).strip() if brand else detect_brand(f"{title} {name_en}"),
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=image_url,
        original_price=original_price if original_price and original_price != current_price else None,
        delivery_fee_status="unknown",
        availability="in_stock" if (stock_available or 0) > 0 else "out_of_stock" if stock_available == 0 else "unknown",
        raw_payload={
            "source": "tops_next_data_search",
            "sku": sku,
            "stock_available": stock_available,
            "matching_text": " ".join(str(value) for value in (title, name_en, brand or "", sku or "") if value),
        },
    )


async def _tops_build_id(client: httpx.AsyncClient, query: str) -> str | None:
    search_url = build_search_url(TOPS_LOTUS_SEARCH_CONFIG.url_template, query)
    response = await client.get(search_url, headers=TOPS_HTML_HEADERS)
    response.raise_for_status()
    return extract_tops_build_id(response.text)


async def scrape_tops_next_search(query: str, limit: int, live_query: str | None = None) -> list[ProductCandidateRaw]:
    search_query = live_query or browser_search_query(query)
    headers = {
        "User-Agent": SEARCH_USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
        "Referer": build_search_url(TOPS_LOTUS_SEARCH_CONFIG.url_template, search_query),
    }
    async with httpx.AsyncClient(headers=headers, timeout=25.0, verify=False, follow_redirects=True) as client:
        build_id = await _tops_build_id(client, search_query)
        if not build_id:
            return []
        encoded_query = url_friendly_query(search_query)
        next_url = f"{TOPS_SITE_ORIGIN}/_next/data/{build_id}/th/search/{encoded_query}.json"
        response = await client.get(next_url, params={"slug": search_query})
        response.raise_for_status()
        payload = response.json()

    page_props = payload.get("pageProps") if isinstance(payload, dict) else None
    data = page_props.get("data") if isinstance(page_props, dict) else None
    products = data.get("products") if isinstance(data, dict) else []
    candidates = [
        candidate
        for product in products
        if isinstance(product, dict)
        if (candidate := _tops_next_candidate(product))
    ]
    return select_top_candidates(query, dedupe_candidates(candidates), limit=limit)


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
        from app.services.matching_service import top_match_score

        result_limit = limit or 3
        first_error: Exception | None = None
        best_api_outcome: list[ProductCandidateRaw] | None = None
        for live_query in tops_search_queries(query):
            try:
                rows = await scrape_tops_next_search(query, result_limit, live_query=live_query)
                if rows:
                    best_api_outcome = rows
                    break
            except Exception as exc:
                first_error = first_error or exc

        # API returns low-relevance products for some queries; if the top match
        # is weak, prefer the live scraper instead.
        if best_api_outcome and top_match_score(query, best_api_outcome, category) >= 60:
            return best_api_outcome

        for live_query in tops_search_queries(query):
            try:
                rows = await scrape_tops_search(query, result_limit, live_query=live_query)
                if rows:
                    return rows
            except Exception as exc:
                first_error = first_error or exc

        if best_api_outcome:
            return best_api_outcome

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
        if not re.match(TOPS_PRODUCT_URL_PATTERN, product_url, flags=re.IGNORECASE):
            return None
        return await fetch_tops_product_detail(product_url)

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return await self.fetch_product_detail(product_url, location)


import json as _json


def _extract_next_data(html: str) -> dict[str, Any] | None:
    match = re.search(
        r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    if not match:
        return None
    try:
        return _json.loads(match.group(1))
    except _json.JSONDecodeError:
        return None


def _find_tops_product(payload: Any) -> dict[str, Any] | None:
    if isinstance(payload, dict):
        if payload.get("sku") or payload.get("prCode"):
            price = payload.get("price") or payload.get("sellingPrice") or payload.get("finalPrice")
            if price is not None:
                return payload
        for value in payload.values():
            found = _find_tops_product(value)
            if found:
                return found
    elif isinstance(payload, list):
        for item in payload:
            found = _find_tops_product(item)
            if found:
                return found
    return None


async def fetch_tops_product_detail(product_url: str) -> ProductCandidateRaw | None:
    headers = {
        "User-Agent": SEARCH_USER_AGENT,
        **TOPS_HTML_HEADERS,
        "Referer": TOPS_SITE_ORIGIN,
    }
    async with httpx.AsyncClient(timeout=15.0, verify=False, follow_redirects=True) as client:
        response = await client.get(product_url, headers=headers)
        if response.status_code in {401, 403, 429}:
            return None
        response.raise_for_status()
        payload = _extract_next_data(response.text)
    if not payload:
        return None
    product = _find_tops_product(payload)
    if not product:
        return None
    candidate = _tops_next_candidate(product)
    if candidate and candidate.product_url != product_url:
        candidate.product_url = product_url
    return candidate
