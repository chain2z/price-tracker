import asyncio
import json
import re
from typing import Any

import httpx

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand
from app.adapters.browser_search import (
    SEARCH_USER_AGENT,
    SearchPageConfig,
    build_search_url,
    dedupe_candidates,
    raw_json_item_to_candidate,
    scrape_search_page,
    select_top_candidates,
    walk_json_for_candidates,
)


WATSONS_API_SEARCH_URL = "https://api.watsons.co.th/api/v2/wtcth/products/search"
WATSONS_API_PRODUCT_URL = "https://api.watsons.co.th/api/v2/wtcth/products/{code}"
WATSONS_API_TIMEOUT_SECONDS = 4.0
WATSONS_DETAIL_TIMEOUT_SECONDS = 8.0
WATSONS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="watsons",
    store_name="Watsons Thailand",
    url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
    source_label="watsons_playwright_search",
    product_link_selectors=('a[href*="/p/"]', 'a[href*="/product/"]'),
    # wait_ms / scrolls / final_wait_ms trimmed: wait_for_selector +
    # wait_for_function enforce readiness; topK<=10 always fits the first
    # viewport. Saves ~9s per Watsons search.
    scrolls=0,
    wait_ms=500,
    final_wait_ms=0,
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
        code = _extract_watsons_code(product_url)
        if code:
            try:
                payload = await asyncio.wait_for(
                    _fetch_watsons_product(code),
                    timeout=WATSONS_DETAIL_TIMEOUT_SECONDS + 1.0,
                )
            except Exception:
                payload = None
            if isinstance(payload, dict):
                candidate = raw_json_item_to_candidate(
                    WATSONS_SEARCH_CONFIG,
                    payload,
                    "watsons_direct_api_product",
                    product_url,
                )
                if candidate:
                    if candidate.product_url != product_url:
                        candidate.product_url = product_url
                    return candidate

        try:
            html = await _fetch_watsons_html(product_url)
        except Exception:
            html = None
        if html:
            candidate = _watsons_candidate_from_html(product_url, html)
            if candidate:
                return candidate

        try:
            return await asyncio.to_thread(_scrape_watsons_detail_sync, product_url)
        except Exception:
            return None

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return await self.fetch_product_detail(product_url, location)


def _extract_watsons_code(product_url: str) -> str | None:
    match = re.search(r"/p/(BP_\d+)", product_url, flags=re.IGNORECASE)
    if match:
        return match.group(1).upper()
    match = re.search(r"/p/(\d{4,})", product_url)
    if match:
        return f"BP_{match.group(1)}"
    return None


async def _fetch_watsons_html(product_url: str) -> str | None:
    headers = {
        "User-Agent": SEARCH_USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
        "Upgrade-Insecure-Requests": "1",
    }
    timeout = httpx.Timeout(WATSONS_DETAIL_TIMEOUT_SECONDS, connect=3.0)
    async with httpx.AsyncClient(timeout=timeout, verify=False, follow_redirects=True) as client:
        response = await client.get(product_url, headers=headers)
        if response.status_code in {401, 403, 404, 429}:
            return None
        response.raise_for_status()
        return response.text


def _watsons_candidate_from_html(product_url: str, html: str) -> ProductCandidateRaw | None:
    # Watsons embeds the full Angular SSR product state in a
    # `<script id="wtcth-state" type="application/json">` block. That state
    # contains the selected variant's *post-promotion* `price` plus separate
    # `elabOldPrice`/`elabMarkDownPrice` strikethrough fields. The page's
    # JSON-LD only exposes an aggregate (`AggregateOffer` with high/low) and
    # for multi-variant items reports the list price as `price`, so JSON-LD
    # alone misses the sale price.
    candidate = _watsons_candidate_from_ng_state(product_url, html)
    if candidate:
        return candidate
    return _watsons_candidate_from_jsonld(product_url, html)


def _watsons_candidate_from_jsonld(product_url: str, html: str) -> ProductCandidateRaw | None:
    for match in re.finditer(
        r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    ):
        try:
            data = json.loads(match.group(1).strip())
        except json.JSONDecodeError:
            continue
        product = _find_product_node(data)
        if not product:
            continue
        title = str(product.get("name") or "").strip()
        if not title:
            continue
        offer = product.get("offers")
        if isinstance(offer, list):
            offer = offer[0] if offer else None
        # AggregateOffer exposes lowPrice/highPrice; prefer lowPrice since it
        # better matches the displayed post-promotion price for variant items.
        if isinstance(offer, dict):
            price = parse_price(offer.get("lowPrice") or offer.get("price"))
            high_price = parse_price(offer.get("highPrice"))
        else:
            price = None
            high_price = None
        if price is None or price <= 0:
            continue
        original_price = high_price if high_price and high_price > price else None
        availability_raw = str(offer.get("availability") or "") if isinstance(offer, dict) else ""
        image = product.get("image")
        image_url = image if isinstance(image, str) else (image[0] if isinstance(image, list) and image else None)
        brand_value = product.get("brand")
        brand = brand_value.get("name") if isinstance(brand_value, dict) else brand_value
        parsed_size = parse_size(title)
        return ProductCandidateRaw(
            store_slug="watsons",
            store_name="Watsons Thailand",
            title=title[:220],
            product_url=product_url,
            current_price=price,
            brand=str(brand).strip() if brand else detect_brand(title),
            size_text=parsed_size.size_text if parsed_size else None,
            image_url=image_url,
            original_price=original_price,
            availability="in_stock" if "InStock" in availability_raw else "out_of_stock" if "OutOfStock" in availability_raw else "unknown",
            delivery_fee_status="unknown",
            raw_payload={"source": "watsons_jsonld_detail"},
        )
    return None


def _watsons_candidate_from_ng_state(product_url: str, html: str) -> ProductCandidateRaw | None:
    match = re.search(
        r'<script id="wtcth-state"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL,
    )
    if not match:
        return None
    try:
        state = json.loads(match.group(1))
    except json.JSONDecodeError:
        return None

    code = _extract_watsons_code(product_url)
    product_node = _walk_for_watsons_product_node(state, code)
    if not product_node:
        return None

    candidate = raw_json_item_to_candidate(
        WATSONS_SEARCH_CONFIG,
        product_node,
        "watsons_ng_state_detail",
        product_url,
    )
    if not candidate or candidate.current_price <= 0:
        return None
    if candidate.product_url != product_url:
        candidate.product_url = product_url
    return candidate


def _walk_for_watsons_product_node(state: Any, code: str | None) -> dict[str, Any] | None:
    """Find the dict that holds the full product detail (with elab* fields)
    for the requested code. Falls back to the richest detail node available."""
    best: dict[str, Any] | None = None
    best_score = -1

    def _score(node: dict[str, Any]) -> int:
        score = 0
        for key in ("price", "elabPrice", "elabOldPrice", "elabMarkDownPrice", "name"):
            if isinstance(node.get(key), (dict, str)) and node.get(key):
                score += 1
        return score

    def walk(node: Any) -> None:
        nonlocal best, best_score
        if isinstance(node, dict):
            node_code = node.get("code")
            if (
                isinstance(node_code, str)
                and (node.get("price") or node.get("elabPrice") or node.get("elabMarkDownPrice"))
            ):
                if code is None or node_code == code or node_code == f"BP_{code}" or f"BP_{node_code}" == code:
                    score = _score(node)
                    if score > best_score:
                        best = node
                        best_score = score
            for value in node.values():
                if isinstance(value, (dict, list)):
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(state)
    return best


def _find_product_node(node: Any) -> dict[str, Any] | None:
    if isinstance(node, list):
        for item in node:
            found = _find_product_node(item)
            if found:
                return found
        return None
    if isinstance(node, dict):
        types = node.get("@type")
        type_set = {types} if isinstance(types, str) else set(types or [])
        if "Product" in type_set:
            return node
        for value in node.values():
            if isinstance(value, (dict, list)):
                found = _find_product_node(value)
                if found:
                    return found
    return None


async def _fetch_watsons_product(code: str) -> dict[str, Any] | None:
    url = WATSONS_API_PRODUCT_URL.format(code=code)
    headers = {
        "User-Agent": SEARCH_USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
        "Origin": "https://www.watsons.co.th",
        "Referer": f"https://www.watsons.co.th/th/p/{code}",
    }
    params = {"fields": "FULL", "lang": "th", "curr": "THB"}
    timeout = httpx.Timeout(WATSONS_DETAIL_TIMEOUT_SECONDS, connect=3.0)
    async with httpx.AsyncClient(timeout=timeout, verify=False, follow_redirects=True) as client:
        response = await client.get(url, params=params, headers=headers)
        if response.status_code == 404:
            return None
        response.raise_for_status()
        return response.json()


_WATSONS_STEALTH_INIT_SCRIPT = """
Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
Object.defineProperty(navigator, 'languages', { get: () => ['th-TH', 'th', 'en-US', 'en'] });
Object.defineProperty(navigator, 'plugins', { get: () => [1, 2, 3, 4, 5] });
window.chrome = { runtime: {} };
const origQuery = window.navigator.permissions ? window.navigator.permissions.query : null;
if (origQuery) {
    window.navigator.permissions.query = (parameters) => (
        parameters.name === 'notifications'
            ? Promise.resolve({ state: Notification.permission })
            : origQuery(parameters)
    );
}
"""


def _scrape_watsons_detail_sync(product_url: str) -> ProductCandidateRaw | None:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    captured_payloads: list[dict[str, Any]] = []
    html = ""

    with sync_playwright() as playwright:
        # Watsons sits behind Akamai which fingerprints true-headless Chromium.
        # Mirror what the search adapter does: launch headed Chromium with the
        # window positioned far off-screen so it's invisible but has a real
        # browser fingerprint.
        browser = playwright.chromium.launch(
            headless=False,
            args=[
                "--disable-blink-features=AutomationControlled",
                "--no-sandbox",
                "--disable-dev-shm-usage",
                "--disable-features=IsolateOrigins,site-per-process",
                "--window-position=-32000,-32000",
                "--window-size=1280,900",
            ],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 900},
            locale="th-TH",
            user_agent=SEARCH_USER_AGENT,
            timezone_id="Asia/Bangkok",
            extra_http_headers={"Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7"},
        )
        context.add_init_script(_WATSONS_STEALTH_INIT_SCRIPT)
        page = context.new_page()

        def on_response(response):
            lower_url = response.url.lower()
            if "/api/v2/wtcth/products/" not in lower_url:
                return
            if "search" in lower_url:
                return
            content_type = response.headers.get("content-type", "").lower()
            if "json" not in content_type:
                return
            try:
                payload = response.json()
            except Exception:
                return
            if isinstance(payload, dict):
                captured_payloads.append(payload)

        page.on("response", on_response)

        try:
            # Warmup: visit the storefront first so Akamai issues us cookies.
            try:
                warmup = page.goto("https://www.watsons.co.th/th", wait_until="domcontentloaded", timeout=40_000)
                if warmup and warmup.status not in {401, 403, 429}:
                    page.wait_for_timeout(2_500)
            except Exception:
                pass

            response = page.goto(product_url, wait_until="domcontentloaded", timeout=70_000)
            status_code = response.status if response else None
            if status_code in {401, 403, 429}:
                return None
            page.wait_for_timeout(4_000)
            try:
                page.wait_for_selector('script[type="application/ld+json"]', timeout=8_000)
            except PlaywrightTimeoutError:
                pass
            try:
                html = page.content()
            except Exception:
                html = ""
        finally:
            browser.close()

    for payload in captured_payloads:
        candidate = raw_json_item_to_candidate(
            WATSONS_SEARCH_CONFIG,
            payload,
            "watsons_playwright_product_api",
            product_url,
        )
        if candidate and candidate.current_price > 0:
            if candidate.product_url != product_url:
                candidate.product_url = product_url
            return candidate

    if html:
        return _watsons_candidate_from_html(product_url, html)
    return None
