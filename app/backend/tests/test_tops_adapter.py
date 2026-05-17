import pytest

from app.adapters.tops import TopsAdapter


@pytest.mark.asyncio
async def test_tops_empty_fast_search_skips_slow_generic_fallback(monkeypatch):
    async def fake_fast_search(*args, **kwargs):
        return []

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("slow fallback should not run after a normal empty Tops search")

    monkeypatch.delenv("PRICE_TRACKER_TOPS_SLOW_FALLBACK", raising=False)
    monkeypatch.setattr("app.adapters.tops.scrape_tops_search", fake_fast_search)
    monkeypatch.setattr("app.adapters.tops.scrape_search_page", fail_if_called)

    rows = await TopsAdapter().search_products("missing product", limit=3)

    assert rows == []
