import asyncio
import json
import threading
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import func
from sqlmodel import Session, desc, select

from app.adapters import get_adapters
from app.adapters.base import ProductCandidateRaw
from app.config import get_settings
from app.models import PriceSnapshot, ProductCandidate, Store, WatchedProduct, WatchlistCollection, WatchlistItemTag
from app.schemas import (
    NotificationOut,
    ProductCandidateOut,
    RefreshResponse,
    WatchlistCollectionOut,
    WatchlistItemOut,
    WatchlistTagOut,
)
from app.services.location_service import get_location_context
from app.services.notification_service import check_price_below_target
from app.utils.time import utc_now


# Snapshots saved before this moment used the pre-fix Watsons price extractor,
# which returned the list price (`price.value`) instead of the post-promotion
# price held in `discountedPrice` / `bundlePrice`. After deployment, any older
# Watsons snapshot is treated as stale and re-fetched in the background the
# next time the watchlist is listed.
WATSONS_PROMO_FIX_AT = datetime(2026, 5, 20, 0, 0, tzinfo=timezone.utc)

_stale_refresh_lock = threading.Lock()
_stale_refresh_started = False


STORE_HOST_HINTS: dict[str, tuple[str, ...]] = {
    "lotus": ("lotuss.com",),
    "watsons": ("watsons.co.th",),
    "bigc": ("bigc.co.th",),
    "tops": ("tops.co.th",),
    "konvy": ("konvy.com",),
}


def detect_store_slug(product_url: str) -> str | None:
    host = (urlparse(product_url).hostname or "").lower()
    if not host:
        return None
    for slug, hints in STORE_HOST_HINTS.items():
        if any(hint in host for hint in hints):
            return slug
    return None


def _store_names(session: Session) -> dict[str, str]:
    return {store.slug: store.name for store in session.exec(select(Store)).all()}


def _latest_snapshot(session: Session, watched_id: int) -> PriceSnapshot | None:
    return session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.watched_product_id == watched_id)
        .order_by(desc(PriceSnapshot.fetched_at))
    ).first()


def _collection_names(session: Session) -> dict[int, str]:
    return {collection.id or 0: collection.name for collection in session.exec(select(WatchlistCollection)).all()}


def _watchlist_tags(session: Session, watched_id: int) -> list[WatchlistCollection]:
    links = session.exec(
        select(WatchlistItemTag).where(WatchlistItemTag.watched_product_id == watched_id)
    ).all()
    collections: list[WatchlistCollection] = []
    for link in links:
        collection = session.get(WatchlistCollection, link.collection_id)
        if collection:
            collections.append(collection)
    return sorted(collections, key=lambda collection: collection.name)


def _store_tag(session: Session, store_slug: str) -> WatchlistCollection | None:
    return session.exec(
        select(WatchlistCollection).where(
            WatchlistCollection.is_system == True,  # noqa: E712
            WatchlistCollection.store_slug == store_slug,
        )
    ).first()


def watchlist_out(session: Session, item: WatchedProduct) -> WatchlistItemOut:
    stores = _store_names(session)
    tags = _watchlist_tags(session, item.id or 0)
    fallback_collection_id = tags[0].id if tags else item.collection_id
    fallback_collection_name = tags[0].name if tags else _collection_names(session).get(item.collection_id or 0) if item.collection_id else None
    latest = _latest_snapshot(session, item.id or 0)
    latest_price = latest.price if latest else None
    below = bool(item.target_price is not None and latest_price is not None and latest_price <= item.target_price)
    return WatchlistItemOut(
        id=item.id or 0,
        collectionId=fallback_collection_id,
        collectionName=fallback_collection_name,
        tagIds=[tag.id or 0 for tag in tags],
        tags=[
            WatchlistTagOut(
                id=tag.id or 0,
                name=tag.name,
                color=tag.color,
                isSystem=tag.is_system,
                storeSlug=tag.store_slug,
            )
            for tag in tags
        ],
        displayName=item.display_name,
        userQuery=item.user_query,
        storeSlug=item.store_slug,
        storeName=stores.get(item.store_slug, item.store_slug),
        productTitle=item.product_title,
        productUrl=item.product_url,
        imageUrl=item.image_url,
        brand=item.brand,
        sizeText=item.size_text,
        targetPrice=item.target_price,
        notifyWhenBelowTarget=item.notify_when_below_target,
        isActive=item.is_active,
        latestPrice=latest_price,
        latestOriginalPrice=latest.original_price if latest else None,
        latestAvailability=latest.availability if latest else None,
        latestFetchedAt=latest.fetched_at if latest else None,
        belowTarget=below,
        createdAt=item.created_at,
        updatedAt=item.updated_at,
    )


def _validate_collection(session: Session, collection_id: int | None) -> None:
    if collection_id is not None and not session.get(WatchlistCollection, collection_id):
        raise ValueError("ไม่พบแท็ก")


def _clean_tag_ids(tag_ids: list[int] | None) -> list[int]:
    clean: list[int] = []
    for tag_id in tag_ids or []:
        if tag_id not in clean:
            clean.append(tag_id)
    return clean


def _validate_tag_ids(session: Session, tag_ids: list[int], store_slug: str | None = None) -> None:
    for tag_id in tag_ids:
        collection = session.get(WatchlistCollection, tag_id)
        if not collection:
            raise ValueError("Tag not found")
        if store_slug and collection.is_system and collection.store_slug != store_slug:
            raise ValueError("Store tags can only be used with items from that store")


def _normalize_item_tag_ids(session: Session, store_slug: str, tag_ids: list[int] | None) -> list[int]:
    clean_tag_ids = _clean_tag_ids(tag_ids)
    _validate_tag_ids(session, clean_tag_ids, store_slug)
    store_tag = _store_tag(session, store_slug)
    if store_tag and store_tag.id and store_tag.id not in clean_tag_ids:
        clean_tag_ids.insert(0, store_tag.id)
    return clean_tag_ids


def _set_item_tags(session: Session, item: WatchedProduct, tag_ids: list[int]) -> None:
    watched_id = item.id or 0
    clean_tag_ids = _normalize_item_tag_ids(session, item.store_slug, tag_ids)
    existing = session.exec(
        select(WatchlistItemTag).where(WatchlistItemTag.watched_product_id == watched_id)
    ).all()
    for link in existing:
        session.delete(link)
    for tag_id in clean_tag_ids:
        session.add(WatchlistItemTag(watched_product_id=watched_id, collection_id=tag_id))
    item.collection_id = clean_tag_ids[0] if clean_tag_ids else None


def add_to_watchlist(
    session: Session,
    candidate_id: int,
    target_price: float | None,
    notify_when_below_target: bool,
    collection_id: int | None = None,
    tag_ids: list[int] | None = None,
) -> WatchedProduct:
    candidate = session.get(ProductCandidate, candidate_id)
    if not candidate:
        raise ValueError("ไม่พบสินค้าที่เลือก")
    # Treat the product URL as the dedupe key: a user who re-adds something
    # they already follow gets the existing row back instead of a duplicate.
    existing = session.exec(
        select(WatchedProduct).where(WatchedProduct.product_url == candidate.product_url)
    ).first()
    if existing:
        return existing
    clean_tag_ids = _clean_tag_ids(tag_ids)
    if collection_id is not None and collection_id not in clean_tag_ids:
        clean_tag_ids.insert(0, collection_id)
    clean_tag_ids = _normalize_item_tag_ids(session, candidate.store_slug, clean_tag_ids)
    item = WatchedProduct(
        collection_id=clean_tag_ids[0] if clean_tag_ids else None,
        display_name=candidate.title,
        user_query=candidate.title,
        store_slug=candidate.store_slug,
        product_title=candidate.title,
        product_url=candidate.product_url,
        image_url=candidate.image_url,
        brand=candidate.brand,
        size_text=candidate.size_text,
        target_price=target_price,
        notify_when_below_target=notify_when_below_target,
    )
    session.add(item)
    session.commit()
    session.refresh(item)
    _set_item_tags(session, item, clean_tag_ids)
    session.add(item)
    session.commit()
    session.refresh(item)
    if candidate.current_price > 0:
        snapshot = PriceSnapshot(
            watched_product_id=item.id or 0,
            store_slug=item.store_slug,
            product_url=item.product_url,
            price=candidate.current_price,
            original_price=candidate.original_price,
            promotion_price=candidate.promotion_price,
            member_price=candidate.member_price,
            delivery_fee=candidate.delivery_fee,
            availability=candidate.availability,
            discount_text=candidate.discount_text,
            fetched_at=candidate.fetched_at,
        )
        session.add(snapshot)
        session.commit()
    return item


def list_watchlist(session: Session) -> list[WatchlistItemOut]:
    rows = session.exec(select(WatchedProduct).order_by(desc(WatchedProduct.created_at))).all()
    out = [watchlist_out(session, row) for row in rows]
    _maybe_kick_stale_watsons_refresh(session, rows)
    return out


def _maybe_kick_stale_watsons_refresh(session: Session, rows: list[WatchedProduct]) -> None:
    """Trigger a one-shot background refresh of Watsons items whose last
    snapshot was saved before the post-promotion price fix landed."""
    global _stale_refresh_started
    with _stale_refresh_lock:
        if _stale_refresh_started:
            return
        stale_ids: list[int] = []
        for item in rows:
            if item.store_slug != "watsons" or not item.is_active or item.id is None:
                continue
            latest = _latest_snapshot(session, item.id)
            if latest is None:
                stale_ids.append(item.id)
                continue
            fetched_at = latest.fetched_at
            if fetched_at.tzinfo is None:
                fetched_at = fetched_at.replace(tzinfo=timezone.utc)
            if fetched_at < WATSONS_PROMO_FIX_AT:
                stale_ids.append(item.id)
        if not stale_ids:
            return
        _stale_refresh_started = True

    threading.Thread(
        target=lambda: asyncio.run(_refresh_items_in_background(stale_ids)),
        name="watsons-stale-refresh",
        daemon=True,
    ).start()


async def _refresh_items_in_background(watched_ids: list[int]) -> None:
    from app.database import engine

    adapters = get_adapters()
    timeout_seconds = get_settings().per_store_timeout_seconds
    with Session(engine) as session:
        location = get_location_context(session)
        items = [
            item
            for watched_id in watched_ids
            if (item := session.get(WatchedProduct, watched_id)) and item.is_active
        ]
        schedulable = [(item, adapter) for item in items if (adapter := adapters.get(item.store_slug))]
        if not schedulable:
            return
        raw_results = await asyncio.gather(
            *(_fetch_one_for_refresh(adapter, item.product_url, location, timeout_seconds) for item, adapter in schedulable),
            return_exceptions=False,
        )
        for (item, _adapter), raw in zip(schedulable, raw_results):
            if not raw or raw.current_price <= 0:
                continue
            snapshot = PriceSnapshot(
                watched_product_id=item.id or 0,
                store_slug=item.store_slug,
                product_url=item.product_url,
                price=raw.current_price,
                original_price=raw.original_price,
                promotion_price=raw.promotion_price,
                member_price=raw.member_price,
                delivery_fee=raw.delivery_fee,
                availability=raw.availability,
                discount_text=raw.discount_text,
                fetched_at=raw.fetched_at,
            )
            session.add(snapshot)
            session.commit()


def collection_out(session: Session, collection: WatchlistCollection) -> WatchlistCollectionOut:
    count = session.exec(
        select(func.count(WatchlistItemTag.watched_product_id)).where(WatchlistItemTag.collection_id == collection.id)
    ).one()
    return WatchlistCollectionOut(
        id=collection.id or 0,
        name=collection.name,
        color=collection.color,
        isSystem=collection.is_system,
        storeSlug=collection.store_slug,
        itemCount=count,
        createdAt=collection.created_at,
        updatedAt=collection.updated_at,
    )


def list_collections(session: Session) -> list[WatchlistCollectionOut]:
    rows = session.exec(select(WatchlistCollection).order_by(WatchlistCollection.name)).all()
    return [collection_out(session, row) for row in rows]


def create_collection(session: Session, name: str, color: str) -> WatchlistCollection:
    clean_name = name.strip()
    if not clean_name:
        raise ValueError("กรุณาตั้งชื่อแท็ก")
    existing = session.exec(select(WatchlistCollection).where(WatchlistCollection.name == clean_name)).first()
    if existing:
        raise ValueError("มีแท็กชื่อนี้อยู่แล้ว")
    collection = WatchlistCollection(name=clean_name, color=color.strip() or "#0f766e")
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def update_collection(session: Session, collection_id: int, name: str | None = None, color: str | None = None) -> WatchlistCollection:
    collection = session.get(WatchlistCollection, collection_id)
    if not collection:
        raise ValueError("ไม่พบแท็ก")
    if collection.is_system:
        raise ValueError("Store tags cannot be edited")
    if name is not None:
        clean_name = name.strip()
        if not clean_name:
            raise ValueError("กรุณาตั้งชื่อแท็ก")
        duplicate = session.exec(
            select(WatchlistCollection).where(
                WatchlistCollection.name == clean_name,
                WatchlistCollection.id != collection_id,
            )
        ).first()
        if duplicate:
            raise ValueError("มีแท็กชื่อนี้อยู่แล้ว")
        collection.name = clean_name
    if color is not None:
        collection.color = color.strip() or "#0f766e"
    collection.updated_at = utc_now()
    session.add(collection)
    session.commit()
    session.refresh(collection)
    return collection


def delete_collection(session: Session, collection_id: int) -> None:
    collection = session.get(WatchlistCollection, collection_id)
    if not collection:
        raise ValueError("ไม่พบแท็ก")
    if collection.is_system:
        raise ValueError("Store tags cannot be deleted")
    links = session.exec(select(WatchlistItemTag).where(WatchlistItemTag.collection_id == collection_id)).all()
    for link in links:
        session.delete(link)
    rows = session.exec(select(WatchedProduct).where(WatchedProduct.collection_id == collection_id)).all()
    for item in rows:
        item.collection_id = None
        item.updated_at = utc_now()
        session.add(item)
    session.delete(collection)
    session.commit()


def update_watchlist_item(
    session: Session,
    watched_id: int,
    target_price: float | None = None,
    notify_when_below_target: bool | None = None,
    is_active: bool | None = None,
    collection_id: int | None = None,
    update_collection: bool = False,
    tag_ids: list[int] | None = None,
    update_tags: bool = False,
) -> WatchedProduct:
    item = session.get(WatchedProduct, watched_id)
    if not item:
        raise ValueError("ไม่พบรายการติดตาม")
    if target_price is not None:
        item.target_price = target_price
    if notify_when_below_target is not None:
        item.notify_when_below_target = notify_when_below_target
    if is_active is not None:
        item.is_active = is_active
    if update_collection:
        _validate_collection(session, collection_id)
        _set_item_tags(session, item, [collection_id] if collection_id is not None else [])
    if update_tags:
        clean_tag_ids = _normalize_item_tag_ids(session, item.store_slug, tag_ids)
        _set_item_tags(session, item, clean_tag_ids)
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def delete_watchlist_item(session: Session, watched_id: int) -> None:
    item = session.get(WatchedProduct, watched_id)
    if not item:
        raise ValueError("ไม่พบรายการติดตาม")
    links = session.exec(select(WatchlistItemTag).where(WatchlistItemTag.watched_product_id == watched_id)).all()
    for link in links:
        session.delete(link)
    session.delete(item)
    session.commit()


async def _fetch_one_for_refresh(adapter, product_url: str, location, timeout_seconds: float) -> ProductCandidateRaw | None:
    """Fetch a single item's live price with a per-item timeout. Returns None on failure."""
    try:
        return await asyncio.wait_for(
            adapter.fetch_price(product_url, location),
            timeout=timeout_seconds,
        )
    except Exception:
        return None


async def refresh_watchlist(session: Session) -> RefreshResponse:
    adapters = get_adapters()
    location = get_location_context(session)
    timeout_seconds = get_settings().per_store_timeout_seconds
    notifications: list[NotificationOut] = []
    rows = session.exec(select(WatchedProduct).where(WatchedProduct.is_active == True)).all()  # noqa: E712

    # Only schedule items that have a working adapter.
    schedulable = [(item, adapter) for item in rows if (adapter := adapters.get(item.store_slug))]
    if not schedulable:
        return RefreshResponse(refreshedCount=0, notifications=notifications)

    # Fetch every store in parallel, mirroring how /api/search/multi runs adapters.
    raw_results = await asyncio.gather(
        *(_fetch_one_for_refresh(adapter, item.product_url, location, timeout_seconds) for item, adapter in schedulable),
        return_exceptions=False,
    )

    # DB writes stay sequential — sqlmodel sessions are not safe to share concurrently.
    refreshed_count = 0
    for (item, _adapter), raw in zip(schedulable, raw_results):
        if not raw or raw.current_price <= 0:
            continue
        refreshed_count += 1
        snapshot = PriceSnapshot(
            watched_product_id=item.id or 0,
            store_slug=item.store_slug,
            product_url=item.product_url,
            price=raw.current_price,
            original_price=raw.original_price,
            promotion_price=raw.promotion_price,
            member_price=raw.member_price,
            delivery_fee=raw.delivery_fee,
            availability=raw.availability,
            discount_text=raw.discount_text,
            fetched_at=raw.fetched_at,
        )
        session.add(snapshot)
        session.commit()
        note = check_price_below_target(item, snapshot)
        if note:
            notifications.append(note)
    return RefreshResponse(refreshedCount=refreshed_count, notifications=notifications)


def _candidate_preview_out(raw: ProductCandidateRaw, store_name: str) -> ProductCandidateOut:
    return ProductCandidateOut(
        id=0,
        storeSlug=raw.store_slug,
        storeName=store_name,
        title=raw.title,
        brand=raw.brand,
        sizeText=raw.size_text,
        productUrl=raw.product_url,
        imageUrl=raw.image_url,
        currentPrice=raw.current_price,
        originalPrice=raw.original_price,
        promotionPrice=raw.promotion_price,
        memberPrice=raw.member_price,
        discountText=raw.discount_text,
        deliveryFee=raw.delivery_fee,
        deliveryFeeStatus=raw.delivery_fee_status if raw.delivery_fee_status in ("available", "unknown", "not_supported") else "unknown",
        availability=raw.availability if raw.availability in ("in_stock", "out_of_stock", "unknown") else "unknown",
        matchScore=100.0,
        matchReason="ดึงจาก URL โดยตรง",
        fetchedAt=raw.fetched_at,
    )


async def preview_product_by_url(session: Session, product_url: str) -> ProductCandidateOut:
    slug = detect_store_slug(product_url)
    if not slug:
        raise ValueError("URL นี้ยังไม่รองรับ — ใช้ Lotus's, Watsons, Big C, Tops หรือ Konvy")
    adapter = get_adapters().get(slug)
    if not adapter:
        raise ValueError("Adapter ไม่พร้อมใช้งานสำหรับร้านนี้")
    location = get_location_context(session)
    try:
        raw = await adapter.fetch_product_detail(product_url, location)
    except Exception as exc:
        raise ValueError(f"ไม่สามารถดึงข้อมูลสินค้าจาก URL นี้ได้: {exc}") from exc
    if not raw or raw.current_price <= 0:
        raise ValueError("ดึงข้อมูลได้ แต่ไม่พบราคาที่ใช้ได้จากหน้านี้")
    store_name = _store_names(session).get(slug, slug)
    return _candidate_preview_out(raw, store_name)


async def add_watched_product_by_url(
    session: Session,
    product_url: str,
    target_price: float | None,
    notify_when_below_target: bool,
    collection_id: int | None = None,
    tag_ids: list[int] | None = None,
) -> WatchedProduct:
    # Short-circuit before the live preview fetch: re-adding an already-followed
    # URL just returns the existing row.
    existing = session.exec(
        select(WatchedProduct).where(WatchedProduct.product_url == product_url)
    ).first()
    if existing:
        return existing
    preview = await preview_product_by_url(session, product_url)
    candidate = ProductCandidate(
        search_session_id=0,
        store_slug=preview.storeSlug,
        title=preview.title,
        normalized_title=preview.title.lower(),
        brand=preview.brand,
        size_text=preview.sizeText,
        product_url=preview.productUrl,
        image_url=preview.imageUrl,
        current_price=preview.currentPrice,
        original_price=preview.originalPrice,
        promotion_price=preview.promotionPrice,
        member_price=preview.memberPrice,
        discount_text=preview.discountText,
        delivery_fee=preview.deliveryFee,
        delivery_fee_status=preview.deliveryFeeStatus,
        availability=preview.availability,
        match_score=preview.matchScore,
        match_reason=preview.matchReason,
        raw_payload_json=json.dumps({"source": "add_by_url"}),
        fetched_at=preview.fetchedAt,
    )
    session.add(candidate)
    session.commit()
    session.refresh(candidate)
    return add_to_watchlist(
        session,
        candidate.id or 0,
        target_price,
        notify_when_below_target,
        collection_id,
        tag_ids,
    )
