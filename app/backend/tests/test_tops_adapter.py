import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.tops import TopsAdapter, tops_search_queries


def test_tops_search_queries_keep_thai_exact_query_then_thai_fallback():
    query = "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"

    assert tops_search_queries(query) == [query, "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"]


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


@pytest.mark.asyncio
async def test_tops_uses_thai_fallback_after_exact_query_is_empty(monkeypatch):
    query = "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"
    calls: list[str | None] = []

    async def fake_fast_search(_query, _limit, live_query=None):
        calls.append(live_query)
        if live_query == "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01":
            return [
                ProductCandidateRaw(
                    store_slug="tops",
                    store_name="Tops Thailand",
                    title="Crying Thaiger Sriracha Hot Chilli Sauce 220g",
                    product_url="https://example.test/product",
                    current_price=35,
                )
            ]
        return []

    monkeypatch.delenv("PRICE_TRACKER_TOPS_SLOW_FALLBACK", raising=False)
    monkeypatch.setattr("app.adapters.tops.scrape_tops_search", fake_fast_search)

    rows = await TopsAdapter().search_products(query, limit=3)

    assert [query, "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"] == calls
    assert len(rows) == 1
