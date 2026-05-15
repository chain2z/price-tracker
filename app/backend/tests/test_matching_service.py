from types import SimpleNamespace

import pytest

from app.adapters.mock_lotus import MockLotusAdapter
from app.services.matching_service import score_and_sort_candidates
from app.services.notification_service import check_price_below_target


@pytest.mark.asyncio
async def test_matching_returns_top_three_candidates():
    adapter = MockLotusAdapter()
    rows = await adapter.search_products("กันแดดบิโอเร 50g", "skincare")
    scored = score_and_sort_candidates("กันแดดบิโอเร 50g", rows, "skincare", limit=3)
    assert len(scored) <= 3
    assert len(scored) >= 1
    assert scored[0].raw.brand == "biore"
    assert scored[0].match_score >= scored[-1].match_score
    assert "ชื่อสินค้า" in scored[0].match_reason


@pytest.mark.asyncio
async def test_matching_does_not_return_unrelated_low_confidence_products():
    adapter = MockLotusAdapter()
    rows = await adapter.search_products("สินค้าที่ไม่มีใน mock", None)
    scored = score_and_sort_candidates("สินค้าที่ไม่มีใน mock", rows, None, limit=3)
    assert scored == []


def test_notification_when_price_below_target():
    watched = SimpleNamespace(id=7, display_name="กันแดดบิโอเร", target_price=300, notify_when_below_target=True)
    snapshot = SimpleNamespace(price=289)
    notification = check_price_below_target(watched, snapshot)
    assert notification is not None
    assert notification.watchedProductId == 7
    assert "ต่ำกว่าราคาเป้าหมาย" in notification.message
