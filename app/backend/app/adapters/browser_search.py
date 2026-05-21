import asyncio
import os
import re
import unicodedata
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote, unquote, urlparse

from app.adapters.base import AdapterNotImplementedError, ProductCandidateRaw
from app.utils.price_parser import parse_price
from app.utils.size_parser import parse_size
from app.utils.text_normalization import detect_brand, normalize_text


SEARCH_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/124.0.0.0 Safari/537.36"
)

COOKIE_BUTTON_LABELS = ["ยอมรับ", "ตกลง", "Accept", "accept", "ปิด", "Close"]
NOISE_WORDS = [
    "เพิ่มลงรถเข็น",
    "หยิบใส่ตะกร้า",
    "ซื้อเลย",
    "รายละเอียดสินค้า",
    "จัดส่ง",
    "รับที่สาขา",
    "คะแนน",
    "รีวิว",
]
LOW_VALUE_TITLE_PATTERNS = [
    r"^tops\s+prime\s+only!?$",
    r"^prime\s+only!?$",
    r"^member\s+only!?$",
]
THAI_BODY_WASH_TERMS = (
    "\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33",
    "\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e4d\u0e32",
    "\u0e1a\u0e2d\u0e14\u0e35\u0e49\u0e27\u0e2d\u0e0a",
    "\u0e2a\u0e1a\u0e39\u0e48\u0e40\u0e2b\u0e25\u0e27",
    "\u0e40\u0e08\u0e25\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33",
)
THAI_SUNSCREEN_TERMS = (
    "\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14",
    "\u0e04\u0e23\u0e35\u0e21\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14",
    "\u0e42\u0e25\u0e0a\u0e31\u0e48\u0e19\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14",
)
THAI_TEXT_RE = re.compile(r"[\u0e00-\u0e7f]")


@dataclass(frozen=True)
class SearchPageConfig:
    store_slug: str
    store_name: str
    url_template: str
    source_label: str
    product_link_selectors: tuple[str, ...] = ('a[href*="/product/"]', 'a[href*="/p/"]')
    product_url_pattern: str | None = None
    scrolls: int = 3
    wait_ms: int = 4_000
    final_wait_ms: int = 0
    page_timeout_ms: int = 45_000
    max_raw_candidates: int = 24
    headless: bool = True
    timezone_id: str | None = None
    extra_http_headers: tuple[tuple[str, str], ...] = ()
    json_response_markers: tuple[str, ...] = ()
    api_url_templates: tuple[str, ...] = ()
    excluded_ancestor_selectors: tuple[str, ...] = (
        "[role='dialog']",
        "[aria-modal='true']",
        ".modal",
        ".popup",
        ".overlay",
        ".drawer",
        ".campaign",
        ".promotion",
        ".advertisement",
        "[class*='modal']",
        "[class*='popup']",
        "[class*='overlay']",
        "[class*='drawer']",
        "[class*='campaign']",
        "[class*='advert']",
        "[id*='modal']",
        "[id*='popup']",
        "[id*='overlay']",
    )
    exclude_fixed_overlays: bool = True


def url_friendly_query(query: str) -> str:
    return quote(query, safe="")


def build_search_url(template: str, query: str) -> str:
    return template.format(query=url_friendly_query(query))


def browser_search_query(query: str) -> str:
    raw_query = unicodedata.normalize("NFC", query).lower()
    if THAI_TEXT_RE.search(raw_query):
        return query
    if any(term in raw_query for term in THAI_BODY_WASH_TERMS):
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "body wash", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if any(term in raw_query for term in THAI_SUNSCREEN_TERMS):
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "sunscreen", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)

    normalized = normalize_text(query)
    if "body wash" in normalized:
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "body wash", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "sunscreen" in normalized:
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "sunscreen", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "chili sauce" in normalized or "chilli sauce" in normalized or "sriracha" in normalized:
        parsed_size = parse_size(query)
        parts = ["chili sauce", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "hand soap" in normalized or "hand wash" in normalized:
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "hand soap", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "cotton bud" in normalized or "cotton swab" in normalized:
        parsed_size = parse_size(query)
        parts = ["cotton bud", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "cotton sheet" in normalized:
        parsed_size = parse_size(query)
        parts = ["cotton sheet", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "cotton pad" in normalized:
        parsed_size = parse_size(query)
        parts = ["cotton pad", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    if "soap" in normalized:
        brand = detect_brand(query)
        parsed_size = parse_size(query)
        parts = [brand, "soap", parsed_size.size_text if parsed_size else None]
        return " ".join(part for part in parts if part)
    return query


def _clean_text(value: str | None) -> str:
    if not value:
        return ""
    return re.sub(r"\s+", " ", value.replace("\u200b", " ")).strip()


def _parse_prices(text: str) -> list[float]:
    prices: list[float] = []
    patterns = [
        r"฿\s*([0-9]{1,3}(?:,[0-9]{3})*(?:\.\d{1,2})?|[0-9]+(?:\.\d{1,2})?)",
        r"([0-9]{1,3}(?:,[0-9]{3})*(?:\.\d{1,2})?|[0-9]+(?:\.\d{1,2})?)\s*บาท",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, flags=re.IGNORECASE):
            price = parse_price(match.group(0))
            if price is not None:
                prices.append(price)
    return prices


def _first_text_value(obj: dict[str, Any], keys: list[str]) -> str:
    for key in keys:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return _clean_text(value)
    return ""


def _abs_url(value: str, base_url: str) -> str:
    value = _clean_text(value)
    if not value:
        return ""
    if value.startswith("//"):
        return f"https:{value}"
    if value.startswith(("http://", "https://")):
        return value
    parsed = urlparse(base_url)
    origin = f"{parsed.scheme}://{parsed.netloc}"
    if value.startswith("/"):
        return f"{origin}{value}"
    return f"{origin}/{value}"


def _price_value(value: Any) -> float | None:
    if isinstance(value, dict):
        # value/formattedValue come first because SAP Hybris price dicts wrap
        # the actual amount in those keys; the remaining keys are a defensive
        # fallback for less-structured payloads. wasPrice is intentionally
        # absent so a price dict that nests an unrelated wasPrice doesn't leak
        # the original price back as the current price.
        for key in ["value", "formattedValue", "price", "sellingPrice", "actualPrice"]:
            price = _price_value(value.get(key))
            if price is not None:
                return price
        return None
    return parse_price(value)


def _first_price(obj: dict[str, Any], keys: list[str]) -> float | None:
    for key in keys:
        price = _price_value(obj.get(key))
        if price is not None:
            return price
    return None


# Hybris stores (Watsons) keep the list/base price on `price` and surface the
# post-promotion price on a separate field. Watsons additionally adds an
# `elab*` family of fields: `elabMarkDownPrice` is the sale price for the
# selected variant, `elabPrice` / `elabOldPrice` are the list/strikethrough.
_SALE_PRICE_KEYS = [
    "bundlePrice",
    "discountedPrice",
    "promotionPrice",
    "promotionPriceValue",
    "memberPrice",
    "clubPrice",
    "elabMarkDownPrice",
]
_LIST_PRICE_KEYS = ["price", "sellingPrice", "actualPrice", "currentPrice"]
_ORIGINAL_PRICE_KEYS = [
    "wasPrice",
    "originalPrice",
    "strikePrice",
    "listPrice",
    "basePrice",
    "elabOldPrice",
    "elabPrice",
]


def _resolve_current_and_original_price(obj: dict[str, Any]) -> tuple[float, float | None]:
    list_price = _first_price(obj, _LIST_PRICE_KEYS)
    sale_price = _first_price(obj, _SALE_PRICE_KEYS)
    was_price = _first_price(obj, _ORIGINAL_PRICE_KEYS)

    # Pick the actual selling price (lowest available among list and any
    # promo-style fields). Anything strictly higher becomes the original.
    candidates = [price for price in (list_price, sale_price) if price and price > 0]
    if not candidates:
        return 0.0, was_price if was_price and was_price > 0 else None

    current_price = min(candidates)
    original_candidate: float | None = None
    if sale_price and list_price and list_price > sale_price:
        original_candidate = list_price
    if was_price and was_price > current_price:
        if not original_candidate or was_price > original_candidate:
            original_candidate = was_price

    if original_candidate and original_candidate <= current_price:
        original_candidate = None
    return current_price, original_candidate


def _watsons_product_code(value: str) -> str | None:
    match = re.search(r"(?:^|/)BP_(\d+)(?:$|[/?#])", value, flags=re.IGNORECASE)
    if match:
        return match.group(1)
    match = re.fullmatch(r"BP_(\d+)|(\d{4,})", value.strip(), flags=re.IGNORECASE)
    if match:
        return match.group(1) or match.group(2)
    return None


def _image_from_json(obj: dict[str, Any], base_url: str) -> str:
    for key in ["image", "imageUrl", "thumbnail", "thumbnailUrl", "mainImage", "picture"]:
        value = obj.get(key)
        if isinstance(value, str) and value.strip():
            return _abs_url(value, base_url)
        if isinstance(value, dict):
            image = _abs_url(_first_text_value(value, ["url", "src", "imageUrl"]), base_url)
            if image:
                return image

    images = obj.get("images")
    if isinstance(images, list):
        for item in images:
            if isinstance(item, str):
                image = _abs_url(item, base_url)
            elif isinstance(item, dict):
                image = _abs_url(_first_text_value(item, ["url", "src", "imageUrl"]), base_url)
            else:
                image = ""
            if image:
                return image
    return ""


def raw_json_item_to_candidate(config: SearchPageConfig, obj: dict[str, Any], source: str, search_url: str) -> ProductCandidateRaw | None:
    title = _first_text_value(obj, ["name", "productName", "title", "displayName", "baseProductName"])
    code = _first_text_value(obj, ["code", "productCode", "sku", "id"])
    product_url = _first_text_value(obj, ["url", "productUrl", "pdpUrl", "link", "href"])
    if product_url:
        product_url = _abs_url(product_url, search_url)
    elif config.store_slug == "watsons" and code:
        if code.startswith("BP_"):
            product_url = f"https://www.watsons.co.th/th/p/{code}"
        elif re.match(r"^\d{4,}$", code):
            product_url = f"https://www.watsons.co.th/th/p/BP_{code}"

    # Watsons product URLs must look like https://www.watsons.co.th/{locale}/.../p/BP_{code}.
    # Anything else (brand/category sub-objects picked up by the recursive
    # JSON walker, or path-relative URLs that lost the /th/ prefix when the
    # abs-url helper resolved them against the search URL) leads to a 404.
    # Rebuild from the code if available, otherwise drop the row.
    if config.store_slug == "watsons":
        is_product_path = bool(product_url) and "/p/BP_" in product_url
        has_locale = bool(product_url) and ("/th/" in product_url or "/en/" in product_url)
        if not (is_product_path and has_locale):
            if code and code.startswith("BP_"):
                product_url = f"https://www.watsons.co.th/th/p/{code}"
            elif code and re.match(r"^\d{4,}$", code):
                product_url = f"https://www.watsons.co.th/th/p/BP_{code}"
            else:
                return None

    image_url = _image_from_json(obj, search_url)
    current_price, original_price = _resolve_current_and_original_price(obj)

    brand_value = obj.get("brand")
    brand = _clean_text(brand_value.get("name") or brand_value.get("code")) if isinstance(brand_value, dict) else _clean_text(brand_value)
    brand = brand or detect_brand(title)

    product_url_like = "/p/BP_" in product_url or "/th/p/" in product_url or "/en/p/" in product_url
    code_like = bool(code and (code.startswith("BP_") or re.match(r"^\d{4,}$", code)))
    has_product_fields = bool(title and (current_price > 0 or image_url or product_url or code_like))
    if not (has_product_fields or product_url_like):
        return None
    if config.store_slug == "watsons" and code_like and current_price <= 0 and not image_url:
        return None

    if not title:
        title = f"{config.store_name} product {code}".strip()
    if not product_url:
        return None

    parsed_size = parse_size(title)
    raw_text = _clean_text(" ".join(str(obj.get(key, "")) for key in ["name", "summary", "description", "brandName"]))
    return ProductCandidateRaw(
        store_slug=config.store_slug,
        store_name=config.store_name,
        title=title[:220],
        product_url=product_url,
        current_price=current_price,
        brand=brand or None,
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=image_url or None,
        original_price=original_price if original_price and original_price != current_price else None,
        discount_text=None if current_price > 0 else "ไม่พบราคาจากข้อมูลสินค้า",
        delivery_fee_status="unknown",
        availability="unknown",
        raw_payload={
            "source": source,
            "search_url": search_url,
            "code": code,
            "matching_text": f"{title} {brand or ''} {raw_text}",
            "raw_text": raw_text[:1000],
        },
    )


def walk_json_for_candidates(config: SearchPageConfig, data: Any, source: str, search_url: str) -> list[ProductCandidateRaw]:
    candidates: list[ProductCandidateRaw] = []
    seen_ids: set[int] = set()

    def walk(value: Any) -> None:
        if id(value) in seen_ids:
            return
        seen_ids.add(id(value))

        if isinstance(value, dict):
            candidate = raw_json_item_to_candidate(config, value, source, search_url)
            if candidate:
                candidates.append(candidate)

            for key in ["products", "results", "items", "entries", "data", "content", "response"]:
                if key in value:
                    walk(value[key])

            for nested in value.values():
                if isinstance(nested, (dict, list)):
                    walk(nested)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(data)
    return candidates


def dedupe_candidates(candidates: list[ProductCandidateRaw]) -> list[ProductCandidateRaw]:
    deduped: dict[str, ProductCandidateRaw] = {}
    for candidate in candidates:
        if candidate.store_slug == "watsons":
            key = _watsons_product_code(candidate.product_url) or candidate.product_url or candidate.title.lower()
        else:
            key = candidate.product_url or candidate.title.lower()
        existing = deduped.get(key)
        if existing is None:
            deduped[key] = candidate
            continue
        existing_score = sum(bool(getattr(existing, field)) for field in ["current_price", "image_url", "brand", "size_text", "original_price"])
        candidate_score = sum(bool(getattr(candidate, field)) for field in ["current_price", "image_url", "brand", "size_text", "original_price"])
        if candidate_score > existing_score:
            deduped[key] = candidate
    return list(deduped.values())


def normalize_product_name(raw_name: str, raw_text: str) -> str:
    name = _clean_text(raw_name)
    if not name or len(name) < 5:
        name = raw_text

    name = re.sub(r"^(?:\u0e1f\u0e23\u0e35|free)\s+", " ", name, flags=re.IGNORECASE)
    name = re.sub(r"\b\d(?:\.\d)?\s*/\s*5(?:\.0)?\b", " ", name)
    name = re.sub(r"\s+-\d{1,2}%", " ", name)
    name = re.sub(r"\u0e3f\s*[0-9,]+(?:\.\d{1,2})?", " ", name)
    name = re.sub(r"฿\s*[0-9,]+(?:\.\d{1,2})?", " ", name)
    name = re.sub(r"[0-9,]+(?:\.\d{1,2})?\s*บาท", " ", name)
    for word in NOISE_WORDS:
        name = name.replace(word, " ")

    chunks = [_clean_text(part) for part in re.split(r"[\n|•]+", name) if _clean_text(part)]
    if chunks:
        chunks = [chunk for chunk in chunks if not re.search(r"^(฿|[0-9,.]+\s*บาท)", chunk)] or chunks
        name = max(chunks, key=len)
    return _clean_text(name)[:220]


def title_from_product_url(product_url: str) -> str:
    path = urlparse(product_url).path.rstrip("/")
    slug = unquote(path.split("/")[-1])
    slug = re.sub(r"\.\d+$", "", slug)
    slug = re.sub(r"-\d{5,}$", "", slug)
    slug = slug.replace("-", " ")
    slug = re.sub(r"\buv\b", "UV", slug, flags=re.IGNORECASE)
    slug = re.sub(r"\bspf\b", "SPF", slug, flags=re.IGNORECASE)
    slug = re.sub(r"\bpa\b", "PA", slug, flags=re.IGNORECASE)
    title = slug.title()
    title = re.sub(r"\bUv\b", "UV", title)
    title = re.sub(r"\bSpf\b", "SPF", title)
    title = re.sub(r"\bPa\b", "PA", title)
    return re.sub(r"(\d+(?:\.\d+)?)\s*(Ml|G|Kg|L)\b", lambda match: f"{match.group(1)}{match.group(2).lower()}", title)


def _best_title(visible_title: str, product_url: str) -> str:
    url_title = title_from_product_url(product_url)
    if url_title and any(re.search(pattern, visible_title, flags=re.IGNORECASE) for pattern in LOW_VALUE_TITLE_PATTERNS):
        return url_title
    if not visible_title:
        return url_title
    if url_title and re.search(r"[a-zA-Z]", url_title) and not re.search(r"[a-zA-Z]", visible_title):
        return url_title
    return visible_title


def raw_search_item_to_candidate(config: SearchPageConfig, item: dict[str, str]) -> ProductCandidateRaw | None:
    product_url = _clean_text(item.get("product_url"))
    raw_text = _clean_text(item.get("raw_text"))
    title = _best_title(normalize_product_name(_clean_text(item.get("raw_name")), raw_text), product_url)
    if not product_url or not title or len(title) < 5:
        return None

    prices = _parse_prices(raw_text)
    url_title = title_from_product_url(product_url)
    current_price = prices[0] if prices else 0.0
    original_price = prices[1] if len(prices) > 1 and prices[1] != current_price else None
    parsed_size = parse_size(f"{title} {raw_text}")
    return ProductCandidateRaw(
        store_slug=config.store_slug,
        store_name=config.store_name,
        title=title,
        product_url=product_url,
        current_price=current_price,
        brand=detect_brand(title),
        size_text=parsed_size.size_text if parsed_size else None,
        image_url=_clean_text(item.get("image_url")) or None,
        original_price=original_price,
        discount_text=None if current_price > 0 else "ไม่พบราคาจากหน้าเว็บ",
        delivery_fee_status="unknown",
        availability="unknown",
        raw_payload={
            "source": config.source_label,
            "search_url": item.get("search_url"),
            "live_query": item.get("live_query"),
            "matching_text": f"{title} {url_title} {raw_text}",
            "raw_text": raw_text[:1000],
        },
    )


def select_top_candidates(query: str, candidates: list[ProductCandidateRaw], limit: int = 3) -> list[ProductCandidateRaw]:
    from app.services.matching_service import score_and_sort_candidates

    return [item.raw for item in score_and_sort_candidates(query, candidates, None, limit=limit)]


def _scrape_search_page_sync(query: str, config: SearchPageConfig, limit: int = 3) -> list[ProductCandidateRaw]:
    try:
        from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
        from playwright.sync_api import sync_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    live_query = browser_search_query(query)
    search_url = build_search_url(config.url_template, live_query)
    selector = ", ".join(config.product_link_selectors)
    excluded_selector = ", ".join(config.excluded_ancestor_selectors)
    raw_items: list[dict[str, str]] = []
    json_candidates: list[ProductCandidateRaw] = []
    json_responses: list[tuple[str, Any]] = []
    debug = os.getenv("PRICE_TRACKER_DEBUG_SCRAPER") == "true"

    def log_debug(message: str) -> None:
        if debug:
            print(f"[scraper:{config.store_slug}] {message}", flush=True)

    launch_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
    if not config.headless:
        launch_args.extend(["--window-position=-32000,-32000", "--window-size=1280,900"])

    log_debug("starting playwright")
    with sync_playwright() as playwright:
        log_debug("launching browser")
        browser = playwright.chromium.launch(
            headless=config.headless,
            args=launch_args,
        )
        context_kwargs: dict[str, Any] = {
            "viewport": {"width": 1440, "height": 1400},
            "locale": "th-TH",
            "user_agent": SEARCH_USER_AGENT,
        }
        if config.timezone_id:
            context_kwargs["timezone_id"] = config.timezone_id
        if config.extra_http_headers:
            context_kwargs["extra_http_headers"] = dict(config.extra_http_headers)
        context = browser.new_context(**context_kwargs)
        page = context.new_page()
        if config.json_response_markers:
            markers = tuple(marker.lower() for marker in config.json_response_markers)

            def handle_response(response):
                lower_url = response.url.lower()
                if not any(marker in lower_url for marker in markers):
                    return
                content_type = response.headers.get("content-type", "")
                if "json" not in content_type.lower():
                    return
                try:
                    json_responses.append((response.url, response.json()))
                except Exception:
                    return

            page.on("response", handle_response)
        try:
            log_debug(f"goto {search_url}")
            response = page.goto(search_url, wait_until="domcontentloaded", timeout=config.page_timeout_ms)
            status_code = response.status if response else None
            log_debug(f"goto status {status_code}; wait {config.wait_ms}ms")
            page.wait_for_timeout(config.wait_ms)
            try:
                body_text = page.locator("body").inner_text(timeout=5_000)
            except Exception:
                body_text = ""
            log_debug("body text read")
            if status_code in {401, 403, 429} or "Access Denied" in body_text or "Just a moment" in body_text:
                raise AdapterNotImplementedError(f"{config.store_name} blocked browser search with status {status_code}.")

            for label in COOKIE_BUTTON_LABELS:
                try:
                    page.get_by_text(label, exact=False).first.click(timeout=700)
                    page.wait_for_timeout(250)
                except Exception:
                    pass

            try:
                log_debug("waiting for product selector")
                page.wait_for_selector(selector, timeout=12_000)
            except PlaywrightTimeoutError:
                pass
            if config.product_url_pattern:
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
                        arg={"selector": selector, "productUrlPattern": config.product_url_pattern},
                        timeout=12_000,
                    )
                except PlaywrightTimeoutError:
                    pass

            for _ in range(config.scrolls):
                log_debug("scroll")
                page.mouse.wheel(0, 2600)
                page.wait_for_timeout(900)

            if config.final_wait_ms:
                log_debug(f"final wait {config.final_wait_ms}ms")
                page.wait_for_timeout(config.final_wait_ms)

            if config.api_url_templates:
                log_debug("fetching api candidates")
                api_urls = [template.format(query=url_friendly_query(live_query)) for template in config.api_url_templates]
                api_results = page.evaluate(
                    """
                    async (urls) => {
                        const results = [];
                        for (const url of urls) {
                            try {
                                const res = await fetch(url, {
                                    method: "GET",
                                    credentials: "include",
                                    headers: {
                                        "accept": "application/json, text/plain, */*",
                                        "x-requested-with": "XMLHttpRequest"
                                    }
                                });
                                const text = await res.text();
                                let data = null;
                                try { data = JSON.parse(text); } catch (error) {}
                                results.push({ url, status: res.status, data });
                            } catch (error) {
                                results.push({ url, status: "FETCH_ERROR", error: String(error), data: null });
                            }
                        }
                        return results;
                    }
                    """,
                    api_urls,
                )
                for result in api_results:
                    data = result.get("data")
                    if data is not None:
                        json_candidates.extend(walk_json_for_candidates(config, data, f"api-fetch:{result.get('url', '')[:90]}", search_url))

            for url, data in json_responses:
                log_debug(f"walking json {url}")
                json_candidates.extend(walk_json_for_candidates(config, data, f"network-json:{url[:90]}", search_url))

            log_debug("evaluating dom")
            raw_items = page.evaluate(
                """
                ({ selector, productUrlPattern, excludedSelector, excludeFixedOverlays, maxItems, searchUrl, liveQuery }) => {
                    function text(el) {
                        return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                    }
                    function hasExcludedAncestor(el) {
                        if (excludedSelector) {
                            try {
                                if (el.closest(excludedSelector)) return true;
                            } catch (error) {}
                        }
                        if (!excludeFixedOverlays) return false;
                        let current = el;
                        for (let i = 0; i < 10; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const style = window.getComputedStyle(current);
                            const zIndex = Number.parseInt(style.zIndex || "0", 10);
                            const rect = current.getBoundingClientRect();
                            const coversLargeArea = rect.width > window.innerWidth * 0.35 && rect.height > window.innerHeight * 0.25;
                            if ((style.position === "fixed" || style.position === "sticky") && zIndex >= 10 && coversLargeArea) {
                                return true;
                            }
                        }
                        return false;
                    }
                    function pickCard(a) {
                        let current = a;
                        let best = a;
                        for (let i = 0; i < 9; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const t = text(current);
                            const hasPrice = /฿|บาท/.test(t);
                            const hasUsablePrice = /\\u0e3f|\\u0e1a\\u0e32\\u0e17/.test(t) || hasPrice;
                            const hasImg = !!current.querySelector("img");
                            const productLinks = current.querySelectorAll(selector).length;
                            if ((hasImg || productLinks >= 2) && (hasUsablePrice || productLinks >= 1) && t.length >= 10) {
                                best = current;
                                if (hasUsablePrice) break;
                            }
                        }
                        return best;
                    }
                    const anchors = Array.from(document.querySelectorAll(selector));
                    const productRegex = productUrlPattern ? new RegExp(productUrlPattern, "i") : null;
                    const map = new Map();
                    for (const a of anchors) {
                        const href = a.href || a.getAttribute("href") || "";
                        if (!href) continue;
                        if (productRegex && !productRegex.test(href)) continue;
                        if (hasExcludedAncestor(a)) continue;
                        const card = pickCard(a);
                        const img = card.querySelector("img") || a.querySelector("img");
                        const nameCandidates = [
                            a.getAttribute("aria-label") || "",
                            a.getAttribute("title") || "",
                            text(a),
                            img ? img.getAttribute("alt") || "" : "",
                        ].filter(Boolean);
                        const rawName = nameCandidates.find((value) => value.trim().length >= 5) || text(card);
                        const imageUrl = img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "";
                        map.set(href, {
                            product_url: href,
                            image_url: imageUrl,
                            raw_name: rawName,
                            raw_text: text(card),
                            search_url: searchUrl,
                            live_query: liveQuery,
                        });
                        if (map.size >= maxItems) break;
                    }
                    if (map.size === 0 && productRegex) {
                        for (const a of anchors) {
                            const href = a.href || a.getAttribute("href") || "";
                            if (!href || !productRegex.test(href)) continue;
                            const card = pickCard(a);
                            const img = card.querySelector("img") || a.querySelector("img");
                            const rawName = text(a) || (img ? img.getAttribute("alt") || "" : "") || text(card);
                            const imageUrl = img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "";
                            map.set(href, {
                                product_url: href,
                                image_url: imageUrl,
                                raw_name: rawName,
                                raw_text: text(card) || rawName,
                                search_url: searchUrl,
                                live_query: liveQuery,
                            });
                            if (map.size >= maxItems) break;
                        }
                    }
                    return Array.from(map.values());
                }
                """,
                {
                    "selector": selector,
                    "productUrlPattern": config.product_url_pattern,
                    "excludedSelector": excluded_selector,
                    "excludeFixedOverlays": config.exclude_fixed_overlays,
                    "maxItems": config.max_raw_candidates,
                    "searchUrl": search_url,
                    "liveQuery": live_query,
                },
            )
            if not raw_items and config.product_url_pattern:
                raw_items = page.evaluate(
                    """
                    ({ selector, productUrlPattern, maxItems, searchUrl, liveQuery }) => {
                        function text(el) {
                            return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                        }
                        function pickCard(a) {
                            let current = a;
                            let best = a;
                            for (let i = 0; i < 7; i++) {
                                if (!current || !current.parentElement) break;
                                current = current.parentElement;
                                if (text(current).length >= 10) best = current;
                            }
                            return best;
                        }
                        const productRegex = new RegExp(productUrlPattern, "i");
                        const rows = [];
                        const seen = new Set();
                        for (const a of Array.from(document.querySelectorAll(selector))) {
                            const href = a.href || a.getAttribute("href") || "";
                            if (!href || seen.has(href) || !productRegex.test(href)) continue;
                            seen.add(href);
                            const card = pickCard(a);
                            const img = card.querySelector("img") || a.querySelector("img");
                            const rawName = text(a) || (img ? img.getAttribute("alt") || "" : "") || text(card);
                            rows.push({
                                product_url: href,
                                image_url: img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "",
                                raw_name: rawName,
                                raw_text: text(card) || rawName,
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
                        "productUrlPattern": config.product_url_pattern,
                        "maxItems": config.max_raw_candidates,
                        "searchUrl": search_url,
                        "liveQuery": live_query,
                    },
                )
        finally:
            log_debug("closing browser")
            browser.close()

    log_debug(f"raw dom items={len(raw_items)} json candidates={len(json_candidates)}")
    candidates = json_candidates + [candidate for item in raw_items if (candidate := raw_search_item_to_candidate(config, item))]
    candidates = dedupe_candidates(candidates)
    return select_top_candidates(query, candidates, limit=limit)


async def _scrape_search_page_async(query: str, config: SearchPageConfig, limit: int = 3) -> list[ProductCandidateRaw]:
    try:
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError
        from playwright.async_api import async_playwright
    except ImportError as exc:
        raise AdapterNotImplementedError("Playwright is not installed for the backend environment.") from exc

    live_query = browser_search_query(query)
    search_url = build_search_url(config.url_template, live_query)
    selector = ", ".join(config.product_link_selectors)
    excluded_selector = ", ".join(config.excluded_ancestor_selectors)
    raw_items: list[dict[str, str]] = []
    json_candidates: list[ProductCandidateRaw] = []
    json_responses: list[tuple[str, Any]] = []
    launch_args = ["--disable-blink-features=AutomationControlled", "--no-sandbox", "--disable-dev-shm-usage"]
    if not config.headless:
        launch_args.extend(["--window-position=-32000,-32000", "--window-size=1280,900"])

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            headless=config.headless,
            args=launch_args,
        )
        context_kwargs: dict[str, Any] = {
            "viewport": {"width": 1440, "height": 1400},
            "locale": "th-TH",
            "user_agent": SEARCH_USER_AGENT,
        }
        if config.timezone_id:
            context_kwargs["timezone_id"] = config.timezone_id
        if config.extra_http_headers:
            context_kwargs["extra_http_headers"] = dict(config.extra_http_headers)
        context = await browser.new_context(**context_kwargs)
        page = await context.new_page()

        if config.json_response_markers:
            markers = tuple(marker.lower() for marker in config.json_response_markers)

            async def capture_response(response):
                lower_url = response.url.lower()
                if not any(marker in lower_url for marker in markers):
                    return
                content_type = response.headers.get("content-type", "")
                if "json" not in content_type.lower():
                    return
                try:
                    json_responses.append((response.url, await response.json()))
                except Exception:
                    return

            page.on("response", lambda response: asyncio.create_task(capture_response(response)))

        try:
            response = await page.goto(search_url, wait_until="domcontentloaded", timeout=config.page_timeout_ms)
            status_code = response.status if response else None
            await page.wait_for_timeout(config.wait_ms)
            try:
                body_text = await page.locator("body").inner_text(timeout=5_000)
            except Exception:
                body_text = ""
            if status_code in {401, 403, 429} or "Access Denied" in body_text or "Just a moment" in body_text:
                raise AdapterNotImplementedError(f"{config.store_name} blocked browser search with status {status_code}.")

            for label in COOKIE_BUTTON_LABELS:
                try:
                    await page.get_by_text(label, exact=False).first.click(timeout=700)
                    await page.wait_for_timeout(250)
                except Exception:
                    pass

            try:
                await page.wait_for_selector(selector, timeout=12_000)
            except PlaywrightTimeoutError:
                pass
            if config.product_url_pattern:
                try:
                    await page.wait_for_function(
                        """
                        ({ selector, productUrlPattern }) => {
                            const productRegex = new RegExp(productUrlPattern, "i");
                            return Array.from(document.querySelectorAll(selector)).some((anchor) => {
                                const href = anchor.href || anchor.getAttribute("href") || "";
                                return productRegex.test(href);
                            });
                        }
                        """,
                        arg={"selector": selector, "productUrlPattern": config.product_url_pattern},
                        timeout=12_000,
                    )
                except PlaywrightTimeoutError:
                    pass

            for _ in range(config.scrolls):
                await page.mouse.wheel(0, 2600)
                await page.wait_for_timeout(900)

            if config.final_wait_ms:
                await page.wait_for_timeout(config.final_wait_ms)

            for url, data in json_responses:
                json_candidates.extend(walk_json_for_candidates(config, data, f"network-json:{url[:90]}", search_url))

            raw_items = await page.evaluate(
                """
                ({ selector, productUrlPattern, excludedSelector, excludeFixedOverlays, maxItems, searchUrl, liveQuery }) => {
                    function text(el) {
                        return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                    }
                    function hasExcludedAncestor(el) {
                        if (excludedSelector) {
                            try {
                                if (el.closest(excludedSelector)) return true;
                            } catch (error) {}
                        }
                        if (!excludeFixedOverlays) return false;
                        let current = el;
                        for (let i = 0; i < 10; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const style = window.getComputedStyle(current);
                            const zIndex = Number.parseInt(style.zIndex || "0", 10);
                            const rect = current.getBoundingClientRect();
                            const coversLargeArea = rect.width > window.innerWidth * 0.35 && rect.height > window.innerHeight * 0.25;
                            if ((style.position === "fixed" || style.position === "sticky") && zIndex >= 10 && coversLargeArea) {
                                return true;
                            }
                        }
                        return false;
                    }
                    function pickCard(a) {
                        let current = a;
                        let best = a;
                        for (let i = 0; i < 9; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const t = text(current);
                            const hasPrice = /฿|บาท/.test(t);
                            const hasUsablePrice = /\\u0e3f|\\u0e1a\\u0e32\\u0e17/.test(t) || hasPrice;
                            const hasImg = !!current.querySelector("img");
                            const productLinks = current.querySelectorAll(selector).length;
                            if ((hasImg || productLinks >= 2) && (hasUsablePrice || productLinks >= 1) && t.length >= 10) {
                                best = current;
                                if (hasUsablePrice) break;
                            }
                        }
                        return best;
                    }
                    const anchors = Array.from(document.querySelectorAll(selector));
                    const productRegex = productUrlPattern ? new RegExp(productUrlPattern, "i") : null;
                    const map = new Map();
                    for (const a of anchors) {
                        const href = a.href || a.getAttribute("href") || "";
                        if (!href) continue;
                        if (productRegex && !productRegex.test(href)) continue;
                        if (hasExcludedAncestor(a)) continue;
                        const card = pickCard(a);
                        const img = card.querySelector("img") || a.querySelector("img");
                        const nameCandidates = [
                            a.getAttribute("aria-label") || "",
                            a.getAttribute("title") || "",
                            text(a),
                            img ? img.getAttribute("alt") || "" : "",
                        ].filter(Boolean);
                        const rawName = nameCandidates.find((value) => value.trim().length >= 5) || text(card);
                        const imageUrl = img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "";
                        map.set(href, {
                            product_url: href,
                            image_url: imageUrl,
                            raw_name: rawName,
                            raw_text: text(card),
                            search_url: searchUrl,
                            live_query: liveQuery,
                        });
                        if (map.size >= maxItems) break;
                    }
                    if (map.size === 0 && productRegex) {
                        for (const a of anchors) {
                            const href = a.href || a.getAttribute("href") || "";
                            if (!href || !productRegex.test(href)) continue;
                            const card = pickCard(a);
                            const img = card.querySelector("img") || a.querySelector("img");
                            const rawName = text(a) || (img ? img.getAttribute("alt") || "" : "") || text(card);
                            const imageUrl = img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "";
                            map.set(href, {
                                product_url: href,
                                image_url: imageUrl,
                                raw_name: rawName,
                                raw_text: text(card) || rawName,
                                search_url: searchUrl,
                                live_query: liveQuery,
                            });
                            if (map.size >= maxItems) break;
                        }
                    }
                    return Array.from(map.values());
                }
                """,
                {
                    "selector": selector,
                    "productUrlPattern": config.product_url_pattern,
                    "excludedSelector": excluded_selector,
                    "excludeFixedOverlays": config.exclude_fixed_overlays,
                    "maxItems": config.max_raw_candidates,
                    "searchUrl": search_url,
                    "liveQuery": live_query,
                },
            )
            if not raw_items and config.product_url_pattern:
                raw_items = await page.evaluate(
                    """
                    ({ selector, productUrlPattern, maxItems, searchUrl, liveQuery }) => {
                        function text(el) {
                            return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                        }
                        function pickCard(a) {
                            let current = a;
                            let best = a;
                            for (let i = 0; i < 7; i++) {
                                if (!current || !current.parentElement) break;
                                current = current.parentElement;
                                if (text(current).length >= 10) best = current;
                            }
                            return best;
                        }
                        const productRegex = new RegExp(productUrlPattern, "i");
                        const rows = [];
                        const seen = new Set();
                        for (const a of Array.from(document.querySelectorAll(selector))) {
                            const href = a.href || a.getAttribute("href") || "";
                            if (!href || seen.has(href) || !productRegex.test(href)) continue;
                            seen.add(href);
                            const card = pickCard(a);
                            const img = card.querySelector("img") || a.querySelector("img");
                            const rawName = text(a) || (img ? img.getAttribute("alt") || "" : "") || text(card);
                            rows.push({
                                product_url: href,
                                image_url: img ? (img.currentSrc || img.src || img.getAttribute("data-src") || "") : "",
                                raw_name: rawName,
                                raw_text: text(card) || rawName,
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
                        "productUrlPattern": config.product_url_pattern,
                        "maxItems": config.max_raw_candidates,
                        "searchUrl": search_url,
                        "liveQuery": live_query,
                    },
                )
        finally:
            await browser.close()

    candidates = json_candidates + [candidate for item in raw_items if (candidate := raw_search_item_to_candidate(config, item))]
    candidates = dedupe_candidates(candidates)
    return select_top_candidates(query, candidates, limit=limit)


async def scrape_search_page(query: str, config: SearchPageConfig, limit: int = 3) -> list[ProductCandidateRaw]:
    return await asyncio.to_thread(_scrape_search_page_sync, query, config, limit)
