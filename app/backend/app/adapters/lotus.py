import asyncio
import json
import re
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

import httpx
from rapidfuzz import fuzz

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.browser_search import SEARCH_USER_AGENT, SearchPageConfig, scrape_search_page, select_top_candidates
from app.config import get_settings
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand, keyword_set, normalize_text
from app.utils.time import utc_now


LOTUS_API_SEARCH_URL = "https://api-o2o.lotuss.com/lotuss-mobile-bff/product/v5/search"
SITEMAP_INDEX_URL = "https://phoenix.lotuss.com/public/sitemap/th/sitemap.xml"
SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
PRODUCT_SITEMAP_MARKER = "sitemap-products"
CACHE_TTL = timedelta(hours=12)
CACHE_PATH = get_settings().cache_dir / "lotus_products.json"
LOTUS_SEARCH_CONFIG = SearchPageConfig(
    store_slug="lotus",
    store_name="Lotus's",
    url_template="https://www.lotuss.com/th/search/{query}?sort=relevance:DESC",
    source_label="lotus_playwright_search",
    product_link_selectors=('a[href*="/th/product/"]', 'a[href*="/product/"]'),
    scrolls=3,
    wait_ms=4_000,
    max_raw_candidates=36,
)


@dataclass(frozen=True)
class LotusSitemapProduct:
    title: str
    product_url: str
    last_modified: str | None = None


@dataclass(frozen=True)
class _CatalogIndex:
    """Pre-computed scoring artifacts so the per-search loop avoids redoing
    72k× normalize/detect_brand/keyword_set work. Built once per catalog load."""
    products: tuple[LotusSitemapProduct, ...]
    normalized_titles: tuple[str, ...]
    title_tokens: tuple[frozenset[str], ...]
    brands: tuple[str | None, ...]
    token_to_indices: dict[str, list[int]]
    brand_to_indices: dict[str, list[int]]


_PRODUCT_CACHE: list[LotusSitemapProduct] | None = None
_PRODUCT_CACHE_EXPIRES_AT: datetime | None = None
_CATALOG_INDEX: _CatalogIndex | None = None
_CACHE_LOCK = asyncio.Lock()


def _slug_from_url(product_url: str) -> str:
    path = urlparse(product_url).path.rstrip("/")
    slug = path.split("/")[-1]
    return unquote(slug)


def title_from_product_url(product_url: str) -> str:
    slug = _slug_from_url(product_url)
    slug = re.sub(r"-\d{6,}$", "", slug)
    title = slug.replace("-", " ")
    title = re.sub(r"\buv\b", "UV", title, flags=re.IGNORECASE)
    title = re.sub(r"\bspf\b", "SPF", title, flags=re.IGNORECASE)
    title = re.sub(r"\bpa\b", "PA", title, flags=re.IGNORECASE)
    title = title.title()
    title = re.sub(r"\bUv\b", "UV", title)
    title = re.sub(r"\bSpf\b", "SPF", title)
    title = re.sub(r"\bPa\b", "PA", title)
    return re.sub(r"(\d+(?:\.\d+)?)\s*(Ml|G|Kg|L)\b", lambda match: f"{match.group(1)}{match.group(2).lower()}", title)


def _read_disk_cache() -> list[LotusSitemapProduct] | None:
    if not CACHE_PATH.exists():
        return None
    try:
        payload = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        fetched_at = datetime.fromisoformat(payload["fetched_at"])
        if fetched_at.tzinfo is None:
            fetched_at = fetched_at.replace(tzinfo=timezone.utc)
        if fetched_at + CACHE_TTL <= utc_now():
            return None
        return [LotusSitemapProduct(**row) for row in payload["products"]]
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError):
        return None


def _write_disk_cache(products: list[LotusSitemapProduct]) -> None:
    try:
        CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
        CACHE_PATH.write_text(
            json.dumps(
                {
                    "fetched_at": utc_now().isoformat(),
                    "products": [product.__dict__ for product in products],
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
    except OSError:
        return


def _product_from_loc(loc_node: ET.Element) -> LotusSitemapProduct | None:
    loc = loc_node.find("sm:loc", SITEMAP_NS)
    if loc is None or not loc.text or "/th/product/" not in loc.text:
        return None
    lastmod = loc_node.find("sm:lastmod", SITEMAP_NS)
    return LotusSitemapProduct(
        title=title_from_product_url(loc.text),
        product_url=loc.text,
        last_modified=lastmod.text if lastmod is not None else None,
    )


def _build_catalog_index(products: list[LotusSitemapProduct]) -> _CatalogIndex:
    normalized_titles: list[str] = []
    title_tokens: list[frozenset[str]] = []
    brands: list[str | None] = []
    token_to_indices: dict[str, list[int]] = {}
    brand_to_indices: dict[str, list[int]] = {}

    for idx, product in enumerate(products):
        normalized = normalize_text(product.title)
        tokens = frozenset(token for token in normalized.split() if len(token) > 1)
        brand = detect_brand(product.title)
        normalized_titles.append(normalized)
        title_tokens.append(tokens)
        brands.append(brand)
        for token in tokens:
            token_to_indices.setdefault(token, []).append(idx)
        if brand:
            brand_to_indices.setdefault(brand, []).append(idx)

    return _CatalogIndex(
        products=tuple(products),
        normalized_titles=tuple(normalized_titles),
        title_tokens=tuple(title_tokens),
        brands=tuple(brands),
        token_to_indices=token_to_indices,
        brand_to_indices=brand_to_indices,
    )


def _score_indexed_product(
    normalized_query: str,
    query_brand: str | None,
    query_tokens: frozenset[str],
    normalized_title: str,
    product_brand: str | None,
    title_tokens: frozenset[str],
) -> float:
    score = float(fuzz.token_set_ratio(normalized_query, normalized_title))
    if query_brand and product_brand == query_brand:
        score += 65
    if query_tokens:
        score += (len(query_tokens & title_tokens) / len(query_tokens)) * 45
    if normalized_query and normalized_query in normalized_title:
        score += 25
    return score


def _nested_price(value: Any) -> float | None:
    if isinstance(value, dict):
        for key in ("value", "formattedValue", "price", "finalPrice", "regularPrice", "loyaltyMemberPrice"):
            price = _nested_price(value.get(key))
            if price is not None:
                return price
        return None
    return parse_price(value)


def _lotus_price_range(product: dict[str, Any], key: str) -> float | None:
    price_range = product.get("priceRange")
    if not isinstance(price_range, dict):
        return None
    minimum_price = price_range.get("minimumPrice")
    if not isinstance(minimum_price, dict):
        return None
    return _nested_price(minimum_price.get(key))


def _lotus_keyword_candidates(product_url: str) -> list[str]:
    queries: list[str] = []
    match = re.search(r"/th/product/([^/?#]+)", product_url)
    if not match:
        return queries
    slug = match.group(1)
    digit_match = re.search(r"(\d{6,})", slug)
    if digit_match:
        queries.append(digit_match.group(1))
    readable = slug.replace("-", " ").strip()
    if readable and readable not in queries:
        queries.append(readable)
    return queries


def _lotus_product_url(product: dict[str, Any]) -> str:
    url_key = product.get("urlKey") or product.get("url_key")
    if isinstance(url_key, str) and url_key.strip():
        return f"https://www.lotuss.com/th/product/{url_key.strip().lstrip('/')}"
    sku = product.get("sku") or product.get("id")
    if sku:
        return f"https://www.lotuss.com/th/search/{sku}"
    return "https://www.lotuss.com/th"


def _lotus_api_candidate(product: dict[str, Any]) -> ProductCandidateRaw | None:
    title = str(product.get("name") or product.get("title") or "").strip()
    if not title:
        return None

    is_weighted = str(product.get("sellingType") or "").lower() == "weight"
    final_price = _lotus_price_range(product, "finalPrice")
    regular_price = _lotus_price_range(product, "regularPrice")
    loyalty_price = _lotus_price_range(product, "loyaltyMemberPrice")
    final_price_per_unit = parse_price(product.get("finalPricePerUOW"))
    regular_price_per_unit = parse_price(product.get("regularPricePerUOW"))
    loyalty_price_per_unit = parse_price(product.get("loyaltyMemberPricePerUOW"))

    current_price = final_price_per_unit if is_weighted and final_price_per_unit else final_price or final_price_per_unit or regular_price or regular_price_per_unit
    if current_price is None:
        return None

    thumbnail = product.get("thumbnail")
    image_url = thumbnail.get("url") if isinstance(thumbnail, dict) else None
    original_price = regular_price_per_unit if is_weighted and regular_price_per_unit else regular_price or regular_price_per_unit
    member_price = loyalty_price_per_unit if is_weighted and loyalty_price_per_unit else loyalty_price or loyalty_price_per_unit
    stock_status = str(product.get("stockStatus") or "").upper()
    stock_on_hand = parse_price(product.get("stockOnHand"))
    parsed_size = parse_size(title)
    sku = product.get("sku") or product.get("id")
    brand_value = product.get("brand") or product.get("brandName")
    brand = brand_value.get("name") if isinstance(brand_value, dict) else brand_value

    return ProductCandidateRaw(
        store_slug="lotus",
        store_name="Lotus's",
        title=title[:220],
        product_url=_lotus_product_url(product),
        current_price=current_price,
        brand=str(brand).strip() if brand else detect_brand(title),
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=str(image_url).strip() if image_url else None,
        original_price=original_price if original_price and original_price != current_price else None,
        member_price=member_price if member_price and member_price != current_price else None,
        delivery_fee_status="unknown",
        availability="in_stock" if stock_status == "IN_STOCK" or (stock_on_hand or 0) > 0 else "out_of_stock" if stock_status == "OUT_OF_STOCK" or stock_on_hand == 0 else "unknown",
        raw_payload={
            "source": "lotus_mobile_bff_search",
            "sku": sku,
            "price_basis": "per_unit_of_weight" if is_weighted else "item",
            "stock_status": stock_status or None,
            "stock_on_hand": stock_on_hand,
        },
    )


class LotusAdapter(StoreAdapter):
    slug = "lotus"
    name = "Lotus's"

    async def _fetch_products_from_sitemap(self) -> list[LotusSitemapProduct]:
        headers = {"User-Agent": "Mozilla/5.0 PriceTracker/0.1"}
        async with httpx.AsyncClient(headers=headers, timeout=30.0, verify=False, follow_redirects=True) as client:
            index_response = await client.get(SITEMAP_INDEX_URL)
            index_response.raise_for_status()
            index_root = ET.fromstring(index_response.content)
            sitemap_urls = [
                node.text
                for node in index_root.findall(".//sm:loc", SITEMAP_NS)
                if node.text and PRODUCT_SITEMAP_MARKER in node.text
            ]
            if not sitemap_urls:
                raise AdapterNotImplementedError("Lotus's product sitemap was not found.")

            sitemap_responses = await asyncio.gather(*(client.get(url) for url in sitemap_urls))
            products: list[LotusSitemapProduct] = []
            for response in sitemap_responses:
                response.raise_for_status()
                root = ET.fromstring(response.content)
                for url_node in root.findall(".//sm:url", SITEMAP_NS):
                    product = _product_from_loc(url_node)
                    if product:
                        products.append(product)
            return products

    async def _catalog_products(self) -> list[LotusSitemapProduct]:
        global _PRODUCT_CACHE, _PRODUCT_CACHE_EXPIRES_AT, _CATALOG_INDEX

        now = utc_now()
        if _PRODUCT_CACHE is not None and _PRODUCT_CACHE_EXPIRES_AT and _PRODUCT_CACHE_EXPIRES_AT > now:
            return _PRODUCT_CACHE

        async with _CACHE_LOCK:
            now = utc_now()
            if _PRODUCT_CACHE is not None and _PRODUCT_CACHE_EXPIRES_AT and _PRODUCT_CACHE_EXPIRES_AT > now:
                return _PRODUCT_CACHE

            disk_products = _read_disk_cache()
            if disk_products is not None:
                _PRODUCT_CACHE = disk_products
                _PRODUCT_CACHE_EXPIRES_AT = now + CACHE_TTL
                _CATALOG_INDEX = None
                return disk_products

            products = await self._fetch_products_from_sitemap()
            _PRODUCT_CACHE = products
            _PRODUCT_CACHE_EXPIRES_AT = now + CACHE_TTL
            _CATALOG_INDEX = None
            _write_disk_cache(products)
            return products

    async def _catalog_index(self) -> _CatalogIndex:
        global _CATALOG_INDEX
        products = await self._catalog_products()
        if _CATALOG_INDEX is not None:
            return _CATALOG_INDEX
        async with _CACHE_LOCK:
            if _CATALOG_INDEX is not None:
                return _CATALOG_INDEX
            # 72k × normalize_text is CPU-bound (~3-5s); off-thread so we don't
            # stall the asyncio loop and block other concurrent store searches.
            index = await asyncio.to_thread(_build_catalog_index, products)
            _CATALOG_INDEX = index
            return index

    async def _search_api_products(self, query: str, limit: int) -> list[ProductCandidateRaw]:
        headers = {
            "User-Agent": SEARCH_USER_AGENT,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "th-TH,th;q=0.9,en-US;q=0.8,en;q=0.7",
            "Origin": "https://www.lotuss.com",
            "Referer": "https://www.lotuss.com/",
        }
        params = {
            "sort": "relevance:DESC",
            "limit": max(limit * 6, 18),
            "page": 1,
            "seller_id": 3,
        }
        async with httpx.AsyncClient(headers=headers, timeout=25.0, verify=False, follow_redirects=True) as client:
            response = await client.post(LOTUS_API_SEARCH_URL, params=params, json={"keyword": query})
            response.raise_for_status()
            payload = response.json()

        data = payload.get("data") if isinstance(payload, dict) else None
        products = data.get("products") if isinstance(data, dict) else []
        candidates = [
            candidate
            for product in products
            if isinstance(product, dict)
            if (candidate := _lotus_api_candidate(product))
        ]
        return select_top_candidates(query, candidates, limit=limit)

    def _api_query_variants(self, query: str) -> list[str]:
        variants: list[str] = []
        normalized_query = normalize_text(query)
        brand = detect_brand(query)
        brand_first_query = ""
        if brand and normalized_query:
            tokens = [token for token in normalized_query.split() if token != brand]
            brand_first_query = " ".join([brand, *tokens])
        for value in (query, normalized_query, brand_first_query):
            value = value.strip()
            if value and value not in variants:
                variants.append(value)
        return variants

    def _to_raw_candidate(self, product: LotusSitemapProduct) -> ProductCandidateRaw:
        parsed_size = parse_size(product.title)
        return ProductCandidateRaw(
            store_slug=self.slug,
            store_name=self.name,
            title=product.title,
            product_url=product.product_url,
            current_price=0.0,
            brand=detect_brand(product.title),
            size_text=parsed_size.size_text if parsed_size else None,
            discount_text="ราคายังไม่พร้อมจาก sitemap",
            delivery_fee_status="unknown",
            availability="unknown",
            category=None,
            raw_payload={
                "source": "lotus_product_sitemap",
                "price_status": "unknown",
                "last_modified": product.last_modified,
            },
        )

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        from app.services.matching_service import top_match_score

        result_limit = limit or 3

        # Run the API query variants concurrently; previously this looped
        # serially and waited on each variant's full timeout before trying the
        # next, which dominated the failure path.
        best_api_outcome: list[ProductCandidateRaw] | None = None
        variants = self._api_query_variants(query)
        if variants:
            api_outcomes = await asyncio.gather(
                *(self._search_api_products(variant, result_limit) for variant in variants),
                return_exceptions=True,
            )
            for outcome in api_outcomes:
                if isinstance(outcome, list) and outcome:
                    best_api_outcome = outcome
                    break

        # API returns low-relevance products for some queries; if the top match
        # is weak, prefer the live scraper instead.
        if best_api_outcome and top_match_score(query, best_api_outcome, category) >= 60:
            return best_api_outcome

        try:
            live_rows = await scrape_search_page(query, LOTUS_SEARCH_CONFIG, limit=result_limit)
            if live_rows:
                return live_rows
        except Exception:
            pass

        if best_api_outcome:
            return best_api_outcome

        return await self._sitemap_fallback_search(query, result_limit)

    async def _sitemap_fallback_search(self, query: str, result_limit: int) -> list[ProductCandidateRaw]:
        index = await self._catalog_index()
        normalized_query = normalize_text(query)
        query_brand = detect_brand(query)
        query_tokens = frozenset(token for token in normalized_query.split() if len(token) > 1)

        # Inverted-index lookup: only score products that share at least one
        # keyword or brand with the query (typically a few hundred out of 72k).
        candidate_indices: set[int] = set()
        for token in query_tokens:
            candidate_indices.update(index.token_to_indices.get(token, ()))
        if query_brand:
            candidate_indices.update(index.brand_to_indices.get(query_brand, ()))

        if not candidate_indices:
            return []

        scored: list[tuple[float, int]] = []
        for idx in candidate_indices:
            normalized_title = index.normalized_titles[idx]
            title_tokens = index.title_tokens[idx]
            product_brand = index.brands[idx]
            score = _score_indexed_product(
                normalized_query,
                query_brand,
                query_tokens,
                normalized_title,
                product_brand,
                title_tokens,
            )
            keep = (
                (bool(query_brand) and product_brand == query_brand)
                or bool(query_tokens & title_tokens)
                or score >= 58
            )
            if keep:
                scored.append((score, idx))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [self._to_raw_candidate(index.products[idx]) for _, idx in scored[:result_limit]]

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        live = await self._fetch_live_product(product_url)
        if live and live.current_price > 0:
            return live

        for product in await self._catalog_products():
            if product.product_url == product_url:
                return self._to_raw_candidate(product)
        if "/th/product/" in product_url:
            return self._to_raw_candidate(LotusSitemapProduct(title=title_from_product_url(product_url), product_url=product_url))
        return None

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        live = await self._fetch_live_product(product_url)
        if live and live.current_price > 0:
            return live
        return None

    async def _fetch_live_product(self, product_url: str) -> ProductCandidateRaw | None:
        for query in _lotus_keyword_candidates(product_url):
            try:
                rows = await self._search_api_products(query, limit=10)
            except Exception:
                continue
            for row in rows:
                if row.product_url == product_url:
                    return row
            if rows and len(rows) == 1:
                return rows[0]
        try:
            return await asyncio.to_thread(_scrape_lotus_detail_sync, product_url)
        except Exception:
            return None


def _scrape_lotus_detail_sync(product_url: str) -> ProductCandidateRaw | None:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    captured_products: list[dict[str, Any]] = []

    def collect_products(payload: Any) -> None:
        if isinstance(payload, dict):
            if "priceRange" in payload and ("name" in payload or "sku" in payload or "urlKey" in payload):
                captured_products.append(payload)
            for value in payload.values():
                if isinstance(value, (dict, list)):
                    collect_products(value)
        elif isinstance(payload, list):
            for item in payload:
                collect_products(item)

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

        def on_response(response):
            lower_url = response.url.lower()
            if "lotuss-mobile-bff" not in lower_url and "api-o2o.lotuss" not in lower_url:
                return
            content_type = response.headers.get("content-type", "").lower()
            if "json" not in content_type:
                return
            try:
                payload = response.json()
            except Exception:
                return
            collect_products(payload)

        page.on("response", on_response)

        try:
            response = page.goto(product_url, wait_until="domcontentloaded", timeout=70_000)
            status_code = response.status if response else None
            if status_code in {401, 403, 429}:
                return None
            page.wait_for_timeout(5_000)
            try:
                page.wait_for_selector('script[type="application/ld+json"]', timeout=5_000)
            except PlaywrightTimeoutError:
                pass
        finally:
            browser.close()

    target_path = urlparse(product_url).path.rstrip("/").lower()
    fallback_title = title_from_product_url(product_url)
    best: ProductCandidateRaw | None = None
    for product in captured_products:
        # Detail endpoint sometimes returns an empty name; supply a slug-derived
        # title so _lotus_api_candidate doesn't reject the payload.
        if not str(product.get("name") or "").strip():
            product = {**product, "name": fallback_title}
        candidate = _lotus_api_candidate(product)
        if not candidate or candidate.current_price <= 0:
            continue
        candidate_path = urlparse(candidate.product_url).path.rstrip("/").lower()
        if candidate_path == target_path:
            return candidate
        if best is None:
            best = candidate
    if best:
        if best.product_url != product_url:
            best.product_url = product_url
        return best
    return None
