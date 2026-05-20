import asyncio
import json
import re
from typing import Any

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SEARCH_USER_AGENT, SearchPageConfig, scrape_search_page, title_from_product_url
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand


KONVY_PRODUCT_URL_PATTERN = r"https?://www\.konvy\.com/[^/?#]+/[^/?#]+-\d+\.html(?:[?#].*)?$"
KONVY_DETAIL_WAIT_MS = 5_000

KONVY_LOTUS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="konvy",
    store_name="Konvy",
    url_template="https://www.konvy.com/list/?title={query}",
    source_label="konvy_playwright_search",
    product_link_selectors=('a[href*=".html"]',),
    product_url_pattern=KONVY_PRODUCT_URL_PATTERN,
    # wait_ms / scrolls trimmed: wait_for_selector already enforces readiness
    # and topK<=10 always fits the first viewport. Saves ~7s per search.
    scrolls=0,
    wait_ms=500,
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


def _clean_text(value: Any) -> str:
    if not isinstance(value, str):
        return ""
    return re.sub(r"\s+", " ", value.replace("\u200b", " ")).strip()


def _first_product_jsonld(value: Any) -> dict[str, Any] | None:
    if isinstance(value, dict):
        if value.get("@type") == "Product":
            return value
        graph = value.get("@graph")
        if isinstance(graph, list):
            for item in graph:
                product = _first_product_jsonld(item)
                if product:
                    return product
    if isinstance(value, list):
        for item in value:
            product = _first_product_jsonld(item)
            if product:
                return product
    return None


def _product_jsonld_from_scripts(scripts: list[str]) -> dict[str, Any] | None:
    for script in scripts:
        try:
            payload = json.loads(script)
        except json.JSONDecodeError:
            continue
        product = _first_product_jsonld(payload)
        if product:
            return product
    return None


def _offer_price(offers: Any) -> float | None:
    if isinstance(offers, list):
        for offer in offers:
            price = _offer_price(offer)
            if price is not None:
                return price
        return None
    if not isinstance(offers, dict):
        return parse_price(offers)
    for key in ("price", "lowPrice", "highPrice"):
        price = parse_price(offers.get(key))
        if price is not None:
            return price
    return None


def _brand_name(value: Any, title: str) -> str | None:
    if isinstance(value, dict):
        brand = _clean_text(value.get("name"))
    else:
        brand = _clean_text(value)
    return brand or detect_brand(title)


def _first_image(value: Any) -> str | None:
    if isinstance(value, str):
        return _clean_text(value) or None
    if isinstance(value, list):
        for item in value:
            image = _first_image(item)
            if image:
                return image
    if isinstance(value, dict):
        for key in ("url", "contentUrl"):
            image = _clean_text(value.get(key))
            if image:
                return image
    return None


def _prices_from_visible_text(text: str) -> list[float]:
    price_pattern = r"(?:\u0e3f\s*)?[0-9]{1,3}(?:,[0-9]{3})*(?:\.\d{1,2})?|(?:\u0e3f\s*)?[0-9]+(?:\.\d{1,2})?"
    prices: list[float] = []
    seen: set[float] = set()
    for match in re.finditer(rf"\u0e3f\s*(?:{price_pattern})|(?:{price_pattern})\s*\u0e1a\u0e32\u0e17", text):
        price = parse_price(match.group(0))
        if price is None or price <= 0 or price in seen:
            continue
        seen.add(price)
        prices.append(price)
    return prices


def _original_price_from_text(text: str, current_price: float) -> float | None:
    product_section = text.split("\u0e04\u0e38\u0e13\u0e2d\u0e32\u0e08\u0e08\u0e30\u0e0a\u0e2d\u0e1a\u0e2a\u0e34\u0e48\u0e07\u0e19\u0e35\u0e49", 1)[0]
    for price in _prices_from_visible_text(product_section):
        if price > current_price:
            return price
    return None


def _availability_from_jsonld(product: dict[str, Any]) -> str:
    offers = product.get("offers")
    offer = offers[0] if isinstance(offers, list) and offers else offers
    if not isinstance(offer, dict):
        return "unknown"
    availability = _clean_text(offer.get("availability")).lower()
    if "instock" in availability or "in stock" in availability:
        return "in_stock"
    if "outofstock" in availability or "out of stock" in availability:
        return "out_of_stock"
    return "unknown"


def _candidate_from_detail_payload(product_url: str, product: dict[str, Any], body_text: str = "") -> ProductCandidateRaw | None:
    title = _clean_text(product.get("name")) or title_from_product_url(product_url)
    current_price = _offer_price(product.get("offers")) or 0.0
    if not title or current_price <= 0:
        return None

    original_price = _original_price_from_text(body_text, current_price) if body_text else None
    parsed_size = parse_size(title)
    return ProductCandidateRaw(
        store_slug="konvy",
        store_name="Konvy",
        title=title[:220],
        product_url=product_url,
        current_price=current_price,
        brand=_brand_name(product.get("brand"), title),
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=_first_image(product.get("image")),
        original_price=original_price,
        discount_text=None,
        delivery_fee_status="unknown",
        availability=_availability_from_jsonld(product),
        raw_payload={
            "source": "konvy_product_jsonld",
            "sku": _clean_text(product.get("sku")),
            "matching_text": f"{title} {_clean_text(product.get('description'))}",
            "raw_text": body_text[:1000],
        },
    )


def _scrape_konvy_detail_sync(product_url: str) -> ProductCandidateRaw | None:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            headless=True,
            args=["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"],
        )
        context = browser.new_context(
            viewport={"width": 1440, "height": 1400},
            locale="th-TH",
            user_agent=SEARCH_USER_AGENT,
            timezone_id="Asia/Bangkok",
            extra_http_headers={"Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7"},
        )
        page = context.new_page()
        try:
            response = page.goto(product_url, wait_until="domcontentloaded", timeout=70_000)
            status_code = response.status if response else None
            if status_code in {401, 403, 429}:
                raise AdapterNotImplementedError(f"Konvy blocked product page with status {status_code}.")
            page.wait_for_timeout(KONVY_DETAIL_WAIT_MS)
            try:
                page.wait_for_selector('script[type="application/ld+json"]', timeout=10_000)
            except PlaywrightTimeoutError:
                pass
            scripts = page.locator('script[type="application/ld+json"]').all_inner_texts()
            product = _product_jsonld_from_scripts(scripts)
            if not product:
                return None
            try:
                body_text = page.locator("body").inner_text(timeout=5_000)
            except Exception:
                body_text = ""
            return _candidate_from_detail_payload(product_url, product, body_text)
        finally:
            browser.close()


async def scrape_konvy_detail(product_url: str) -> ProductCandidateRaw | None:
    return await asyncio.to_thread(_scrape_konvy_detail_sync, product_url)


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
        if not re.match(KONVY_PRODUCT_URL_PATTERN, product_url, flags=re.IGNORECASE):
            return None
        return await scrape_konvy_detail(product_url)

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return await self.fetch_product_detail(product_url, location)
