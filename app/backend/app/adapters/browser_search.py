import asyncio
import re
from dataclasses import dataclass
from urllib.parse import quote, unquote, urlparse

from app.adapters.base import AdapterNotImplementedError, ProductCandidateRaw
from app.services.matching_service import score_and_sort_candidates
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


@dataclass(frozen=True)
class SearchPageConfig:
    store_slug: str
    store_name: str
    url_template: str
    source_label: str
    product_link_selectors: tuple[str, ...] = ('a[href*="/product/"]', 'a[href*="/p/"]')
    scrolls: int = 3
    wait_ms: int = 4_000
    page_timeout_ms: int = 45_000
    max_raw_candidates: int = 24


def url_friendly_query(query: str) -> str:
    return quote(query, safe="")


def build_search_url(template: str, query: str) -> str:
    return template.format(query=url_friendly_query(query))


def browser_search_query(query: str) -> str:
    normalized = normalize_text(query)
    if "body wash" in normalized:
        brand = detect_brand(query)
        return f"{brand} body wash" if brand else "body wash"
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


def normalize_product_name(raw_name: str, raw_text: str) -> str:
    name = _clean_text(raw_name)
    if not name or len(name) < 5:
        name = raw_text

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
    raw_items: list[dict[str, str]] = []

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
            response = page.goto(search_url, wait_until="domcontentloaded", timeout=config.page_timeout_ms)
            status_code = response.status if response else None
            page.wait_for_timeout(config.wait_ms)
            body_text = page.locator("body").inner_text(timeout=5_000)
            if status_code in {401, 403, 429} or "Access Denied" in body_text or "Just a moment" in body_text:
                raise AdapterNotImplementedError(f"{config.store_name} blocked browser search with status {status_code}.")

            for label in COOKIE_BUTTON_LABELS:
                try:
                    page.get_by_text(label, exact=False).first.click(timeout=700)
                    page.wait_for_timeout(250)
                except Exception:
                    pass

            try:
                page.wait_for_selector(selector, timeout=12_000)
            except PlaywrightTimeoutError:
                pass

            for _ in range(config.scrolls):
                page.mouse.wheel(0, 2600)
                page.wait_for_timeout(900)

            raw_items = page.evaluate(
                """
                ({ selector, maxItems, searchUrl, liveQuery }) => {
                    function text(el) {
                        return (el && (el.innerText || el.textContent) || "").replace(/\\s+/g, " ").trim();
                    }
                    function pickCard(a) {
                        let current = a;
                        let best = a;
                        for (let i = 0; i < 9; i++) {
                            if (!current || !current.parentElement) break;
                            current = current.parentElement;
                            const t = text(current);
                            const hasPrice = /฿|บาท/.test(t);
                            const hasImg = !!current.querySelector("img");
                            const productLinks = current.querySelectorAll(selector).length;
                            if (hasImg && (hasPrice || productLinks >= 1) && t.length >= 10) {
                                best = current;
                                if (hasPrice) break;
                            }
                        }
                        return best;
                    }
                    const anchors = Array.from(document.querySelectorAll(selector));
                    const map = new Map();
                    for (const a of anchors) {
                        const href = a.href || a.getAttribute("href") || "";
                        if (!href) continue;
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
                    return Array.from(map.values());
                }
                """,
                {"selector": selector, "maxItems": config.max_raw_candidates, "searchUrl": search_url, "liveQuery": live_query},
            )
        finally:
            browser.close()

    candidates = [candidate for item in raw_items if (candidate := raw_search_item_to_candidate(config, item))]
    return select_top_candidates(query, candidates, limit=limit)


async def scrape_search_page(query: str, config: SearchPageConfig, limit: int = 3) -> list[ProductCandidateRaw]:
    return await asyncio.to_thread(_scrape_search_page_sync, query, config, limit)
