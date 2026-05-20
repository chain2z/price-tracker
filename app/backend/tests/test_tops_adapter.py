import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.tops import TopsAdapter, _tops_next_candidate, extract_tops_build_id, tops_search_queries


def test_tops_search_queries_keep_thai_exact_query_then_thai_fallback():
    query = "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"

    assert tops_search_queries(query) == [query, "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"]


def test_extract_tops_build_id_from_next_data_link():
    html = '<script src="/_next/data/abc123/th/search/%E0%B8%A2.json"></script>'

    assert extract_tops_build_id(html) == "abc123"


def test_tops_next_candidate_maps_price_image_and_stock():
    row = {
        "name": "\u0e04\u0e2d\u0e25\u0e40\u0e01\u0e15 \u0e22\u0e32\u0e2a\u0e35\u0e1f\u0e31\u0e19 150 \u0e01.",
        "nameEN": "Colgate Toothpaste 150g",
        "sku": "8850000000000",
        "slugName": "colgate-toothpaste-150g-8850000000000",
        "price": 69,
        "originalPrice": 79,
        "pimImage": "/file-assets/8850000000000.jpg",
        "stockAvail": 12,
    }

    candidate = _tops_next_candidate(row)

    assert candidate is not None
    assert candidate.current_price == 69
    assert candidate.original_price == 79
    assert candidate.image_url == "https://assets.tops.co.th/file-assets/8850000000000.jpg"
    assert candidate.availability == "in_stock"
    assert candidate.product_url == "https://www.tops.co.th/th/colgate-toothpaste-150g-8850000000000"
    assert candidate.raw_payload["source"] == "tops_next_data_search"


@pytest.mark.asyncio
async def test_tops_empty_fast_search_skips_slow_generic_fallback(monkeypatch):
    async def fake_fast_search(*args, **kwargs):
        return []

    async def fail_if_called(*args, **kwargs):
        raise AssertionError("slow fallback should not run after a normal empty Tops search")

    monkeypatch.delenv("PRICE_TRACKER_TOPS_SLOW_FALLBACK", raising=False)
    monkeypatch.setattr("app.adapters.tops.scrape_tops_next_search", fake_fast_search)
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
    monkeypatch.setattr("app.adapters.tops.scrape_tops_next_search", fake_fast_search)
    monkeypatch.setattr("app.adapters.tops.scrape_tops_search", fake_fast_search)

    rows = await TopsAdapter().search_products(query, limit=3)

    assert [query, "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"] == calls
    assert len(rows) == 1
