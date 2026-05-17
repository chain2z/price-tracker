import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from sqlmodel import Session, select

from app.adapters import get_adapters
from app.adapters.base import AdapterNotImplementedError, ProductCandidateRaw
from app.config import get_settings
from app.models import ProductCandidate, SearchSession, Store
from app.schemas import ProductCandidateOut, SearchResponse, StoreStatus
from app.services.location_service import get_location_context
from app.services.matching_service import score_and_sort_candidates
from app.utils.time import utc_now
from app.utils.text_normalization import normalize_text


@dataclass
class CacheEntry:
    expires_at: datetime
    response: SearchResponse


_SEARCH_CACHE: dict[str, CacheEntry] = {}


def clear_search_cache() -> int:
    count = len(_SEARCH_CACHE)
    _SEARCH_CACHE.clear()
    return count


def _clamp_top_k(top_k: int | None) -> int:
    settings = get_settings()
    if top_k is None:
        return settings.max_candidates_per_store
    return min(max(top_k, 1), 10)


def _store_search_urls(query: str, store_slugs: list[str]) -> dict[str, str]:
    from app.adapters.bigc import BIGC_SEARCH_CONFIG
    from app.adapters.browser_search import browser_search_query, build_search_url
    from app.adapters.konvy import KONVY_LOTUS_SEARCH_CONFIG
    from app.adapters.lotus import LOTUS_SEARCH_CONFIG
    from app.adapters.tops import TOPS_LOTUS_SEARCH_CONFIG
    from app.adapters.watsons import WATSONS_SEARCH_CONFIG

    configs = {
        "lotus": LOTUS_SEARCH_CONFIG,
        "watsons": WATSONS_SEARCH_CONFIG,
        "bigc": BIGC_SEARCH_CONFIG,
        "tops": TOPS_LOTUS_SEARCH_CONFIG,
        "konvy": KONVY_LOTUS_SEARCH_CONFIG,
    }
    live_query = browser_search_query(query)
    return {
        slug: build_search_url(configs[slug].url_template, live_query)
        for slug in store_slugs
        if slug in configs
    }


def _candidate_out(candidate: ProductCandidate, store_name: str) -> ProductCandidateOut:
    return ProductCandidateOut(
        id=candidate.id or 0,
        storeSlug=candidate.store_slug,
        storeName=store_name,
        title=candidate.title,
        brand=candidate.brand,
        sizeText=candidate.size_text,
        productUrl=candidate.product_url,
        imageUrl=candidate.image_url,
        currentPrice=candidate.current_price,
        originalPrice=candidate.original_price,
        promotionPrice=candidate.promotion_price,
        memberPrice=candidate.member_price,
        discountText=candidate.discount_text,
        deliveryFee=candidate.delivery_fee,
        deliveryFeeStatus=candidate.delivery_fee_status,
        availability=candidate.availability,
        matchScore=candidate.match_score,
        matchReason=candidate.match_reason,
        fetchedAt=candidate.fetched_at,
    )


async def _search_one_store(adapter, query: str, category: str | None, location, top_k: int) -> tuple[str, list[ProductCandidateRaw], StoreStatus]:
    settings = get_settings()
    try:
        rows = await asyncio.wait_for(adapter.search_products(query, None, location, top_k), timeout=settings.per_store_timeout_seconds)
        fallback_reason = getattr(adapter, "last_fallback_reason", None)
        if fallback_reason:
            return adapter.slug, rows, StoreStatus(status="fallback_mock", message=fallback_reason)
        if adapter.slug == "tops" and not rows:
            return adapter.slug, [], StoreStatus(status="loading", message="ท็อปส์กำลังโหลดข้อมูลสินค้า กรุณาลองค้นหาอีกครั้งในอีกสักครู่")
        return adapter.slug, rows, StoreStatus(status="success")
    except asyncio.TimeoutError:
        if adapter.slug == "tops":
            return adapter.slug, [], StoreStatus(status="loading", message="ท็อปส์ใช้เวลาค้นหานานกว่าปกติ กรุณาลองค้นหาอีกครั้ง")
        return adapter.slug, [], StoreStatus(status="timeout", message="ร้านค้านี้ตอบช้าเกินเวลาที่กำหนด")
    except AdapterNotImplementedError:
        return adapter.slug, [], StoreStatus(status="adapter_not_implemented", message="ยังไม่ได้เชื่อมต่อร้านค้าจริง")
    except Exception as exc:
        return adapter.slug, [], StoreStatus(status="unknown_error", message=str(exc))


async def search_products(
    session: Session,
    query: str,
    category: str | None,
    stores: list[str],
    top_k: int | None = None,
    storage_query: str | None = None,
) -> SearchResponse:
    settings = get_settings()
    result_limit = _clamp_top_k(top_k)
    normalized = normalize_text(query)
    store_list = [slug for slug in stores if slug]
    cache_key = json.dumps({"query": normalized, "category": category, "stores": sorted(store_list), "top_k": result_limit})
    now = datetime.now(timezone.utc)
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and cached.expires_at > now:
        return cached.response

    safe_query = storage_query or query
    search_session = SearchSession(query=safe_query, normalized_query=normalized, category=category)
    session.add(search_session)
    session.commit()
    session.refresh(search_session)

    db_stores = {store.slug: store for store in session.exec(select(Store)).all()}
    adapters = get_adapters()
    location = get_location_context(session)
    semaphore = asyncio.Semaphore(settings.max_concurrent_store_searches)

    async def guarded(adapter):
        async with semaphore:
            return await _search_one_store(adapter, query, category, location, result_limit)

    selected_adapters = [adapters[slug] for slug in store_list if slug in adapters and db_stores.get(slug, Store(name="", slug=slug, base_url="")).enabled]
    raw_results = await asyncio.gather(*(guarded(adapter) for adapter in selected_adapters))

    results_by_store: dict[str, list[ProductCandidateOut]] = {}
    statuses: dict[str, StoreStatus] = {}
    for store_slug, rows, status in raw_results:
        statuses[store_slug] = status
        scored = score_and_sort_candidates(query, rows, category, limit=result_limit)
        store_name = db_stores.get(store_slug).name if db_stores.get(store_slug) else store_slug
        output: list[ProductCandidateOut] = []
        for item in scored:
            candidate = ProductCandidate(
                search_session_id=search_session.id or 0,
                store_slug=store_slug,
                title=item.raw.title,
                normalized_title=item.normalized_title,
                brand=item.raw.brand,
                size_text=item.raw.size_text,
                size_value=item.size.size_value if item.size else None,
                size_unit=item.size.size_unit if item.size else None,
                product_url=item.raw.product_url,
                image_url=item.raw.image_url,
                current_price=item.raw.current_price,
                original_price=item.raw.original_price,
                promotion_price=item.raw.promotion_price,
                member_price=item.raw.member_price,
                discount_text=item.raw.discount_text,
                delivery_fee=item.raw.delivery_fee,
                delivery_fee_status=item.raw.delivery_fee_status,
                availability=item.raw.availability,
                match_score=item.match_score,
                match_reason=item.match_reason,
                raw_payload_json=json.dumps(item.raw.raw_payload),
                fetched_at=item.raw.fetched_at,
            )
            session.add(candidate)
            session.commit()
            session.refresh(candidate)
            output.append(_candidate_out(candidate, store_name))
        results_by_store[store_slug] = output

    for slug in store_list:
        statuses.setdefault(slug, StoreStatus(status="adapter_not_found", message="ไม่พบตัวเชื่อมต่อร้านค้า"))
        results_by_store.setdefault(slug, [])

    response = SearchResponse(
        sessionId=search_session.id or 0,
        query=safe_query,
        resultsByStore=results_by_store,
        storeStatuses=statuses,
        storeSearchUrls=_store_search_urls(query, store_list),
    )
    _SEARCH_CACHE[cache_key] = CacheEntry(utc_now() + timedelta(seconds=settings.search_cache_ttl_seconds), response)
    return response
