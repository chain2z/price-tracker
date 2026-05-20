import json
import re
from typing import Any

import httpx

from app.adapters.base import LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SEARCH_USER_AGENT, SearchPageConfig, scrape_search_page
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand


BIGC_SEARCH_CONFIG = SearchPageConfig(
    store_slug="bigc",
    store_name="Big C Thailand",
    url_template="https://www.bigc.co.th/search?q={query}",
    source_label="bigc_playwright_search",
    product_link_selectors=('a[href*="/product/"]',),
    # wait_ms / scrolls trimmed: wait_for_selector already enforces readiness
    # and topK<=10 always fits the first viewport. Saves ~7s per search.
    scrolls=0,
    wait_ms=500,
    max_raw_candidates=24,
)

BIGC_DETAIL_TIMEOUT_SECONDS = 12.0
BIGC_HTML_HEADERS = {
    "User-Agent": SEARCH_USER_AGENT,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
    "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
}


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
        if "bigc.co.th" not in product_url:
            return None
        try:
            payload = await _fetch_bigc_product_payload(product_url)
        except Exception:
            return None
        if not payload:
            return None
        return _bigc_candidate_from_jsonld(product_url, payload)

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return await self.fetch_product_detail(product_url, location)


async def _fetch_bigc_product_payload(product_url: str) -> dict[str, Any] | None:
    timeout = httpx.Timeout(BIGC_DETAIL_TIMEOUT_SECONDS, connect=4.0)
    async with httpx.AsyncClient(timeout=timeout, verify=False, follow_redirects=True) as client:
        response = await client.get(product_url, headers=BIGC_HTML_HEADERS)
        if response.status_code in {401, 403, 429}:
            return None
        response.raise_for_status()
        html = response.text
    return _extract_bigc_jsonld(html)


def _extract_bigc_jsonld(html: str) -> dict[str, Any] | None:
    for match in re.finditer(
        r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>',
        html,
        flags=re.DOTALL | re.IGNORECASE,
    ):
        raw = match.group(1).strip()
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        product = _find_product_jsonld(data)
        if product:
            return product
    return None


def _find_product_jsonld(node: Any) -> dict[str, Any] | None:
    if isinstance(node, list):
        for item in node:
            found = _find_product_jsonld(item)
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
                found = _find_product_jsonld(value)
                if found:
                    return found
    return None


def _bigc_candidate_from_jsonld(product_url: str, product: dict[str, Any]) -> ProductCandidateRaw | None:
    title = str(product.get("name") or "").strip()
    if not title:
        return None
    offers = product.get("offers")
    if isinstance(offers, list):
        offer = offers[0] if offers else None
    else:
        offer = offers
    current_price: float | None = None
    original_price: float | None = None
    availability_raw: str | None = None
    if isinstance(offer, dict):
        current_price = parse_price(offer.get("price") or offer.get("lowPrice"))
        original_price = parse_price(offer.get("priceSpecification", {}).get("price") if isinstance(offer.get("priceSpecification"), dict) else None)
        availability_raw = str(offer.get("availability") or "")
    if current_price is None or current_price <= 0:
        return None

    image = product.get("image")
    image_url = image if isinstance(image, str) else (image[0] if isinstance(image, list) and image else None)
    brand_value = product.get("brand")
    brand = brand_value.get("name") if isinstance(brand_value, dict) else brand_value
    parsed_size = parse_size(title)

    return ProductCandidateRaw(
        store_slug="bigc",
        store_name="Big C Thailand",
        title=title[:220],
        product_url=product_url,
        current_price=current_price,
        brand=str(brand).strip() if brand else detect_brand(title),
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=image_url,
        original_price=original_price if original_price and original_price != current_price else None,
        delivery_fee_status="unknown",
        availability="in_stock" if availability_raw and "InStock" in availability_raw else "out_of_stock" if availability_raw and "OutOfStock" in availability_raw else "unknown",
        raw_payload={"source": "bigc_jsonld_detail"},
    )
