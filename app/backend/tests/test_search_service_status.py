import asyncio

import pytest

from app.services.search_service import _search_one_store


class EmptyTopsAdapter:
    slug = "tops"
    name = "Tops Thailand"

    async def search_products(self, query, category=None, location=None, limit=None):
        return []


class SlowTopsAdapter(EmptyTopsAdapter):
    async def search_products(self, query, category=None, location=None, limit=None):
        await asyncio.sleep(10)
        return []


@pytest.mark.asyncio
async def test_empty_tops_result_reports_no_products_found_in_thai():
    slug, rows, status = await _search_one_store(EmptyTopsAdapter(), "vaseline body wash", None, None, 3)

    assert slug == "tops"
    assert rows == []
    assert status.status == "no_products_found"
    assert status.message == "ไม่พบสินค้าที่ตรงกับคำค้นหาในร้านนี้"


@pytest.mark.asyncio
async def test_tops_timeout_reports_timeout_in_thai(monkeypatch):
    monkeypatch.setattr(
        "app.services.search_service.get_settings",
        lambda: type("Settings", (), {"per_store_timeout_seconds": 0.01})(),
    )
    slug, rows, status = await asyncio.wait_for(
        _search_one_store(SlowTopsAdapter(), "vaseline body wash", None, None, 3),
        timeout=1,
    )

    assert slug == "tops"
    assert rows == []
    assert status.status == "timeout"
    assert status.message == "ร้านค้านี้ตอบช้าเกินเวลาที่กำหนด"
