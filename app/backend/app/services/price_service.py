from sqlmodel import Session, select

from app.models import PriceSnapshot
from app.schemas import PriceSnapshotOut


def get_price_history(session: Session, watched_product_id: int) -> list[PriceSnapshotOut]:
    rows = session.exec(
        select(PriceSnapshot)
        .where(PriceSnapshot.watched_product_id == watched_product_id)
        .order_by(PriceSnapshot.fetched_at)
    ).all()
    return [
        PriceSnapshotOut(
            id=row.id or 0,
            watchedProductId=row.watched_product_id,
            storeSlug=row.store_slug,
            productUrl=row.product_url,
            price=row.price,
            originalPrice=row.original_price,
            promotionPrice=row.promotion_price,
            memberPrice=row.member_price,
            deliveryFee=row.delivery_fee,
            availability=row.availability,
            discountText=row.discount_text,
            fetchedAt=row.fetched_at,
        )
        for row in rows
    ]
