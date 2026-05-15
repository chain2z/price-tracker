from sqlmodel import Session, desc, select

from app.adapters import get_adapters
from app.models import PriceSnapshot, ProductCandidate, Store, WatchedProduct
from app.schemas import NotificationOut, RefreshResponse, WatchlistItemOut
from app.services.location_service import get_location_context
from app.services.notification_service import check_price_below_target
from app.utils.time import utc_now


def _store_names(session: Session) -> dict[str, str]:
    return {store.slug: store.name for store in session.exec(select(Store)).all()}


def _latest_snapshot(session: Session, watched_id: int) -> PriceSnapshot | None:
    return session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.watched_product_id == watched_id)
        .order_by(desc(PriceSnapshot.fetched_at))
    ).first()


def watchlist_out(session: Session, item: WatchedProduct) -> WatchlistItemOut:
    stores = _store_names(session)
    latest = _latest_snapshot(session, item.id or 0)
    latest_price = latest.price if latest else None
    below = bool(item.target_price is not None and latest_price is not None and latest_price <= item.target_price)
    return WatchlistItemOut(
        id=item.id or 0,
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
        latestAvailability=latest.availability if latest else None,
        latestFetchedAt=latest.fetched_at if latest else None,
        belowTarget=below,
        createdAt=item.created_at,
        updatedAt=item.updated_at,
    )


def add_to_watchlist(session: Session, candidate_id: int, target_price: float | None, notify_when_below_target: bool) -> WatchedProduct:
    candidate = session.get(ProductCandidate, candidate_id)
    if not candidate:
        raise ValueError("ไม่พบสินค้าที่เลือก")
    item = WatchedProduct(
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
    return [watchlist_out(session, row) for row in rows]


def update_watchlist_item(
    session: Session,
    watched_id: int,
    target_price: float | None = None,
    notify_when_below_target: bool | None = None,
    is_active: bool | None = None,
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
    item.updated_at = utc_now()
    session.add(item)
    session.commit()
    session.refresh(item)
    return item


def delete_watchlist_item(session: Session, watched_id: int) -> None:
    item = session.get(WatchedProduct, watched_id)
    if not item:
        raise ValueError("ไม่พบรายการติดตาม")
    session.delete(item)
    session.commit()


async def refresh_watchlist(session: Session) -> RefreshResponse:
    adapters = get_adapters()
    location = get_location_context(session)
    notifications: list[NotificationOut] = []
    rows = session.exec(select(WatchedProduct).where(WatchedProduct.is_active == True)).all()  # noqa: E712
    for item in rows:
        adapter = adapters.get(item.store_slug)
        if not adapter:
            continue
        raw = await adapter.fetch_price(item.product_url, location)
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
        note = check_price_below_target(item, snapshot)
        if note:
            notifications.append(note)
    return RefreshResponse(refreshedCount=len(rows), notifications=notifications)
