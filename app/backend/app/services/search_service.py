import asyncio
import json
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import AsyncIterator

from sqlmodel import Session, select

from app.adapters import get_adapters
from app.adapters.base import AdapterNotImplementedError, ProductCandidateRaw
from app.config import get_settings
from app.models import ProductCandidate, SearchSession, Store
from app.schemas import ProductCandidateOut, SearchResponse, StoreStatus
from app.services.location_service import get_location_context
from app.services.matching_service import score_and_sort_candidates
from app.utils.text_normalization import normalize_text
from app.utils.time import utc_now


@dataclass
class CacheEntry:
    expires_at: datetime
    response: SearchResponse


@dataclass
class MultiSearchContext:
    item_id: str
    query: str
    safe_query: str
    cache_key: str
    search_session: SearchSession
    db_stores: dict[str, Store]
    location: object
    selected_adapters: list
    store_list: list[str]
    search_urls: dict[str, str]
    results_by_store: dict[str, list[ProductCandidateOut]]
    statuses: dict[str, StoreStatus]
    remaining: int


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
        if not rows:
            return adapter.slug, [], StoreStatus(status="no_products_found", message="ไม่พบสินค้าที่ตรงกับคำค้นหาในร้านนี้")
        return adapter.slug, rows, StoreStatus(status="success")
    except asyncio.TimeoutError:
        return adapter.slug, [], StoreStatus(status="timeout", message="ร้านค้านี้ตอบช้าเกินเวลาที่กำหนด")
    except AdapterNotImplementedError as exc:
        detail = str(exc).lower()
        if "blocked" in detail or "access denied" in detail or any(code in detail for code in ("401", "403", "429")):
            return adapter.slug, [], StoreStatus(status="adapter_blocked", message="ร้านค้าปฏิเสธหรือบล็อกการค้นหา จึงไม่มีข้อมูลสินค้า")
        return adapter.slug, [], StoreStatus(status="adapter_not_implemented", message="ยังไม่ได้เชื่อมต่อร้านค้าจริง")
    except Exception as exc:
        return adapter.slug, [], StoreStatus(status="unknown_error", message=f"เกิดข้อผิดพลาดระหว่างค้นหา: {exc}")


def _persist_store_results(
    session: Session,
    search_session: SearchSession,
    db_stores: dict[str, Store],
    query: str,
    category: str | None,
    store_slug: str,
    rows: list[ProductCandidateRaw],
    result_limit: int,
) -> list[ProductCandidateOut]:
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
    return output


def _search_cache_key(query: str, category: str | None, store_list: list[str], result_limit: int) -> str:
    return json.dumps({"query": normalize_text(query), "category": category, "stores": sorted(store_list), "top_k": result_limit})


# Transient failures — caching these would lock the user into the error for the full TTL.
_NON_CACHEABLE_STATUSES = frozenset({"timeout", "adapter_blocked", "unknown_error"})


def _is_cacheable(statuses: dict[str, StoreStatus]) -> bool:
    return not any(status.status in _NON_CACHEABLE_STATUSES for status in statuses.values())


def _search_context(
    session: Session,
    query: str,
    category: str | None,
    stores: list[str],
    top_k: int | None,
    storage_query: str | None,
):
    result_limit = _clamp_top_k(top_k)
    normalized = normalize_text(query)
    store_list = [slug for slug in stores if slug]
    safe_query = storage_query or query
    search_session = SearchSession(query=safe_query, normalized_query=normalized, category=category)
    session.add(search_session)
    session.commit()
    session.refresh(search_session)
    db_stores = {store.slug: store for store in session.exec(select(Store)).all()}
    adapters = get_adapters()
    location = get_location_context(session)
    selected_adapters = [
        adapters[slug]
        for slug in store_list
        if slug in adapters and db_stores.get(slug, Store(name="", slug=slug, base_url="")).enabled
    ]
    return result_limit, store_list, safe_query, search_session, db_stores, location, selected_adapters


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
    store_list = [slug for slug in stores if slug]
    cache_key = _search_cache_key(query, category, store_list, result_limit)
    now = datetime.now(timezone.utc)
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and cached.expires_at > now:
        return cached.response

    result_limit, store_list, safe_query, search_session, db_stores, location, selected_adapters = _search_context(
        session,
        query,
        category,
        stores,
        top_k,
        storage_query,
    )
    semaphore = asyncio.Semaphore(settings.max_concurrent_store_searches)

    async def guarded(adapter):
        async with semaphore:
            return await _search_one_store(adapter, query, category, location, result_limit)

    raw_results = await asyncio.gather(*(guarded(adapter) for adapter in selected_adapters))

    results_by_store: dict[str, list[ProductCandidateOut]] = {}
    statuses: dict[str, StoreStatus] = {}
    for store_slug, rows, status in raw_results:
        statuses[store_slug] = status
        results_by_store[store_slug] = _persist_store_results(
            session,
            search_session,
            db_stores,
            query,
            category,
            store_slug,
            rows,
            result_limit,
        )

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
    if _is_cacheable(statuses):
        _SEARCH_CACHE[cache_key] = CacheEntry(utc_now() + timedelta(seconds=settings.search_cache_ttl_seconds), response)
    return response


async def stream_search_products(
    session: Session,
    query: str,
    category: str | None,
    stores: list[str],
    top_k: int | None = None,
    storage_query: str | None = None,
) -> AsyncIterator[dict]:
    settings = get_settings()
    result_limit = _clamp_top_k(top_k)
    store_list = [slug for slug in stores if slug]
    cache_key = _search_cache_key(query, category, store_list, result_limit)
    now = datetime.now(timezone.utc)
    cached = _SEARCH_CACHE.get(cache_key)
    if cached and cached.expires_at > now:
        response = cached.response
        yield {
            "type": "start",
            "sessionId": response.sessionId,
            "query": response.query,
            "resultsByStore": {slug: [] for slug in store_list},
            "storeStatuses": {slug: StoreStatus(status="loading").model_dump(mode="json") for slug in store_list},
            "storeSearchUrls": response.storeSearchUrls,
        }
        for slug in store_list:
            yield {
                "type": "store_result",
                "storeSlug": slug,
                "results": [item.model_dump(mode="json") for item in response.resultsByStore.get(slug, [])],
                "status": response.storeStatuses.get(slug, StoreStatus(status="adapter_not_found")).model_dump(mode="json"),
            }
        yield {"type": "done", "response": response.model_dump(mode="json")}
        return

    result_limit, store_list, safe_query, search_session, db_stores, location, selected_adapters = _search_context(
        session,
        query,
        category,
        stores,
        top_k,
        storage_query,
    )
    search_urls = _store_search_urls(query, store_list)
    results_by_store: dict[str, list[ProductCandidateOut]] = {slug: [] for slug in store_list}
    statuses: dict[str, StoreStatus] = {slug: StoreStatus(status="loading") for slug in store_list}
    selected_slugs = {adapter.slug for adapter in selected_adapters}
    for slug in store_list:
        if slug not in selected_slugs:
            statuses[slug] = StoreStatus(status="adapter_not_found", message="ไม่พบตัวเชื่อมต่อร้านค้า")

    yield {
        "type": "start",
        "sessionId": search_session.id or 0,
        "query": safe_query,
        "resultsByStore": results_by_store,
        "storeStatuses": {slug: status.model_dump(mode="json") for slug, status in statuses.items()},
        "storeSearchUrls": search_urls,
    }

    semaphore = asyncio.Semaphore(settings.max_concurrent_store_searches)

    async def guarded(adapter):
        async with semaphore:
            return await _search_one_store(adapter, query, category, location, result_limit)

    tasks = [asyncio.create_task(guarded(adapter)) for adapter in selected_adapters]
    try:
        for task in asyncio.as_completed(tasks):
            store_slug, rows, status = await task
            statuses[store_slug] = status
            results_by_store[store_slug] = _persist_store_results(
                session,
                search_session,
                db_stores,
                query,
                category,
                store_slug,
                rows,
                result_limit,
            )
            yield {
                "type": "store_result",
                "storeSlug": store_slug,
                "results": [item.model_dump(mode="json") for item in results_by_store[store_slug]],
                "status": status.model_dump(mode="json"),
            }
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()

    for slug in store_list:
        results_by_store.setdefault(slug, [])
        statuses.setdefault(slug, StoreStatus(status="adapter_not_found", message="ไม่พบตัวเชื่อมต่อร้านค้า"))

    response = SearchResponse(
        sessionId=search_session.id or 0,
        query=safe_query,
        resultsByStore=results_by_store,
        storeStatuses=statuses,
        storeSearchUrls=search_urls,
    )
    if _is_cacheable(statuses):
        _SEARCH_CACHE[cache_key] = CacheEntry(utc_now() + timedelta(seconds=settings.search_cache_ttl_seconds), response)
    yield {"type": "done", "response": response.model_dump(mode="json")}


def _response_for_context(context: MultiSearchContext) -> SearchResponse:
    for slug in context.store_list:
        context.results_by_store.setdefault(slug, [])
        context.statuses.setdefault(slug, StoreStatus(status="adapter_not_found", message="ไม่พบตัวเชื่อมต่อร้านค้า"))
    return SearchResponse(
        sessionId=context.search_session.id or 0,
        query=context.safe_query,
        resultsByStore=context.results_by_store,
        storeStatuses=context.statuses,
        storeSearchUrls=context.search_urls,
    )


async def stream_multi_search_products(
    session: Session,
    items: list[tuple[str, str, str]],
    category: str | None,
    stores: list[str],
    top_k: int | None = None,
) -> AsyncIterator[dict]:
    settings = get_settings()
    result_limit = _clamp_top_k(top_k)
    store_list = [slug for slug in stores if slug]
    now = datetime.now(timezone.utc)
    contexts: dict[str, MultiSearchContext] = {}
    cached_responses: dict[str, SearchResponse] = {}

    for item_id, query, storage_query in items:
        cache_key = _search_cache_key(query, category, store_list, result_limit)
        cached = _SEARCH_CACHE.get(cache_key)
        if cached and cached.expires_at > now:
            cached_responses[item_id] = cached.response
            continue

        (
            _result_limit,
            _store_list,
            safe_query,
            search_session,
            db_stores,
            location,
            selected_adapters,
        ) = _search_context(session, query, category, stores, top_k, storage_query)
        statuses: dict[str, StoreStatus] = {slug: StoreStatus(status="loading") for slug in _store_list}
        selected_slugs = {adapter.slug for adapter in selected_adapters}
        for slug in _store_list:
            if slug not in selected_slugs:
                statuses[slug] = StoreStatus(status="adapter_not_found", message="ไม่พบตัวเชื่อมต่อร้านค้า")

        contexts[item_id] = MultiSearchContext(
            item_id=item_id,
            query=query,
            safe_query=safe_query,
            cache_key=cache_key,
            search_session=search_session,
            db_stores=db_stores,
            location=location,
            selected_adapters=selected_adapters,
            store_list=_store_list,
            search_urls=_store_search_urls(query, _store_list),
            results_by_store={slug: [] for slug in _store_list},
            statuses=statuses,
            remaining=len(selected_adapters),
        )

    start_items = []
    for item_id, query, _storage_query in items:
        cached = cached_responses.get(item_id)
        context = contexts.get(item_id)
        if cached:
            start_items.append(
                {
                    "itemId": item_id,
                    "query": cached.query,
                    "sessionId": cached.sessionId,
                    "resultsByStore": {slug: [] for slug in store_list},
                    "storeStatuses": {slug: StoreStatus(status="loading").model_dump(mode="json") for slug in store_list},
                    "storeSearchUrls": cached.storeSearchUrls,
                }
            )
        elif context:
            start_items.append(
                {
                    "itemId": item_id,
                    "query": context.safe_query,
                    "sessionId": context.search_session.id or 0,
                    "resultsByStore": context.results_by_store,
                    "storeStatuses": {slug: status.model_dump(mode="json") for slug, status in context.statuses.items()},
                    "storeSearchUrls": context.search_urls,
                }
            )

    yield {"type": "multi_start", "items": start_items}

    final_responses: dict[str, SearchResponse] = {}
    for item_id, response in cached_responses.items():
        for slug in store_list:
            yield {
                "type": "multi_store_result",
                "itemId": item_id,
                "storeSlug": slug,
                "results": [item.model_dump(mode="json") for item in response.resultsByStore.get(slug, [])],
                "status": response.storeStatuses.get(slug, StoreStatus(status="adapter_not_found")).model_dump(mode="json"),
            }
        final_responses[item_id] = response
        yield {"type": "multi_item_done", "itemId": item_id, "response": response.model_dump(mode="json")}

    semaphore = asyncio.Semaphore(settings.max_concurrent_store_searches)

    async def guarded(context: MultiSearchContext, adapter):
        async with semaphore:
            store_slug, rows, status = await _search_one_store(adapter, context.query, category, context.location, result_limit)
            return context.item_id, store_slug, rows, status

    tasks = [
        asyncio.create_task(guarded(context, adapter))
        for context in contexts.values()
        for adapter in context.selected_adapters
    ]

    try:
        for context in contexts.values():
            if context.remaining == 0:
                response = _response_for_context(context)
                if _is_cacheable(context.statuses):
                    _SEARCH_CACHE[context.cache_key] = CacheEntry(utc_now() + timedelta(seconds=settings.search_cache_ttl_seconds), response)
                final_responses[context.item_id] = response
                yield {"type": "multi_item_done", "itemId": context.item_id, "response": response.model_dump(mode="json")}

        for task in asyncio.as_completed(tasks):
            item_id, store_slug, rows, status = await task
            context = contexts[item_id]
            context.statuses[store_slug] = status
            context.results_by_store[store_slug] = _persist_store_results(
                session,
                context.search_session,
                context.db_stores,
                context.query,
                category,
                store_slug,
                rows,
                result_limit,
            )
            context.remaining -= 1
            yield {
                "type": "multi_store_result",
                "itemId": item_id,
                "storeSlug": store_slug,
                "results": [item.model_dump(mode="json") for item in context.results_by_store[store_slug]],
                "status": status.model_dump(mode="json"),
            }
            if context.remaining == 0:
                response = _response_for_context(context)
                if _is_cacheable(context.statuses):
                    _SEARCH_CACHE[context.cache_key] = CacheEntry(utc_now() + timedelta(seconds=settings.search_cache_ttl_seconds), response)
                final_responses[item_id] = response
                yield {"type": "multi_item_done", "itemId": item_id, "response": response.model_dump(mode="json")}
    finally:
        for task in tasks:
            if not task.done():
                task.cancel()

    yield {
        "type": "multi_done",
        "responses": {item_id: response.model_dump(mode="json") for item_id, response in final_responses.items()},
    }
