from typing import Any

from app.schemas import NotificationOut


def check_price_below_target(watched_product: Any, latest_snapshot: Any) -> NotificationOut | None:
    target = getattr(watched_product, "target_price", None)
    notify = getattr(watched_product, "notify_when_below_target", True)
    price = getattr(latest_snapshot, "price", None)
    if target is None or price is None or not notify:
        return None
    if float(price) <= float(target):
        name = getattr(watched_product, "display_name", getattr(watched_product, "product_title", "สินค้า"))
        return NotificationOut(
            watchedProductId=getattr(watched_product, "id", 0) or 0,
            title="ราคาต่ำกว่าเป้าหมาย",
            message=f"ราคาของ {name} ต่ำกว่าราคาเป้าหมายแล้ว",
            price=float(price),
            targetPrice=float(target),
        )
    return None
