import json

import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.watsons import (
    WatsonsAdapter,
    _extract_watsons_code,
    _watsons_api_candidates,
    _watsons_candidate_from_html,
)


def test_watsons_api_candidates_map_products_to_ranked_rows():
    rows = _watsons_api_candidates(
        "vaseline body wash",
        {
            "products": [
                {
                    "name": "Vaseline Gluta-Hya Serum Burst Body Wash 450ml",
                    "code": "BP_123456",
                    "price": {"formattedValue": "฿199.00", "value": 199},
                    "wasPrice": {"formattedValue": "฿259.00"},
                    "brand": {"name": "Vaseline"},
                    "images": [{"url": "/medias/product.jpg"}],
                }
            ]
        },
        limit=3,
    )

    assert len(rows) == 1
    assert rows[0].title == "Vaseline Gluta-Hya Serum Burst Body Wash 450ml"
    assert rows[0].product_url == "https://www.watsons.co.th/th/p/BP_123456"
    assert rows[0].current_price == 199
    assert rows[0].original_price == 259
    assert rows[0].raw_payload["source"] == "watsons_direct_api_search"


@pytest.mark.asyncio
async def test_watsons_falls_back_to_playwright_when_api_fails(monkeypatch):
    adapter = WatsonsAdapter()

    async def fail_api(*args, **kwargs):
        raise TimeoutError("direct API timed out")

    async def fake_playwright_search(*args, **kwargs):
        return [
            ProductCandidateRaw(
                store_slug="watsons",
                store_name="Watsons Thailand",
                title="Fallback product",
                product_url="https://www.watsons.co.th/th/p/BP_999999",
                current_price=99,
            )
        ]

    monkeypatch.setattr(adapter, "_search_api_products", fail_api)
    monkeypatch.setattr("app.adapters.watsons.scrape_search_page", fake_playwright_search)

    rows = await adapter.search_products("vaseline body wash", limit=3)

    assert len(rows) == 1
    assert rows[0].title == "Fallback product"


def test_extract_watsons_code_handles_bp_and_bare_digits():
    assert _extract_watsons_code("https://www.watsons.co.th/th/some-slug/p/BP_123456") == "BP_123456"
    assert _extract_watsons_code("https://www.watsons.co.th/th/p/123456") == "BP_123456"
    assert _extract_watsons_code("https://example.com/no-code-here") is None


@pytest.mark.asyncio
async def test_watsons_fetch_product_detail_uses_product_api(monkeypatch):
    adapter = WatsonsAdapter()

    async def fake_fetch(code):
        assert code == "BP_123456"
        return {
            "name": "Vaseline Gluta-Hya Serum Burst Body Wash 450ml",
            "code": "BP_123456",
            "price": {"value": 175, "formattedValue": "฿175.00"},
            "wasPrice": {"value": 259, "formattedValue": "฿259.00"},
            "brand": {"name": "Vaseline"},
            "images": [{"url": "/medias/product.jpg"}],
        }

    monkeypatch.setattr("app.adapters.watsons._fetch_watsons_product", fake_fetch)

    url = "https://www.watsons.co.th/th/vaseline-gluta-hya/p/BP_123456"
    candidate = await adapter.fetch_product_detail(url)

    assert candidate is not None
    assert candidate.product_url == url
    assert candidate.current_price == 175
    assert candidate.original_price == 259
    assert candidate.title.startswith("Vaseline Gluta-Hya")


@pytest.mark.asyncio
async def test_watsons_detail_prefers_promo_price_over_list_price(monkeypatch):
    """SAP Hybris product detail keeps the list price on `price` and the
    promotion price on `discountedPrice` / `bundlePrice`. The add-by-URL
    preview must report the promotional price, not the list price."""
    adapter = WatsonsAdapter()

    async def fake_fetch(code):
        return {
            "name": "Garnier Sakura Glow Hyaluron Serum 30ml",
            "code": "BP_555555",
            "price": {"value": 399, "formattedValue": "฿399.00"},
            "discountedPrice": {"value": 279, "formattedValue": "฿279.00"},
            "brand": {"name": "Garnier"},
            "images": [{"url": "/medias/promo.jpg"}],
        }

    monkeypatch.setattr("app.adapters.watsons._fetch_watsons_product", fake_fetch)

    url = "https://www.watsons.co.th/th/garnier-sakura/p/BP_555555"
    candidate = await adapter.fetch_product_detail(url)

    assert candidate is not None
    assert candidate.current_price == 279
    assert candidate.original_price == 399


def test_watsons_html_parser_reads_promo_price_from_angular_state():
    """The product detail HTML embeds an Angular SSR state script that holds
    the selected variant's post-promotion `price` together with the
    `elabOldPrice` strikethrough. The page's JSON-LD reports the aggregate
    high price, so the SSR-state path must win."""
    state = {
        "cx-state": {
            "product": {
                "details": {
                    "entities": {
                        "323281": {
                            "details": {
                                "value": {
                                    "code": "323281",
                                    "name": "Watsons Fable No.22 Bath Oil 500ml",
                                    "price": {
                                        "currencyIso": "THB",
                                        "formattedValue": "฿185.00",
                                        "priceType": "BUY",
                                        "value": 185,
                                    },
                                    "elabPrice": {
                                        "currencyIso": "THB",
                                        "formattedValue": "฿299.00",
                                        "priceType": "BUY",
                                        "value": 299,
                                    },
                                    "elabOldPrice": {
                                        "currencyIso": "THB",
                                        "formattedValue": "฿299.00",
                                        "priceType": "BUY",
                                        "value": 299,
                                    },
                                    "elabMarkDownPrice": {
                                        "currencyIso": "THB",
                                        "formattedValue": "฿185.00",
                                        "priceType": "BUY",
                                        "value": 185,
                                    },
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    jsonld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": "Watsons Fable No.22 Bath Oil 500ml",
        "offers": {
            "@type": "AggregateOffer",
            "price": 299,
            "lowPrice": 185,
            "highPrice": 299,
            "priceCurrency": "THB",
        },
    }
    html = (
        f'<html><body>'
        f'<script id="wtcth-state" type="application/json">{json.dumps(state)}</script>'
        f'<script type="application/ld+json">{json.dumps(jsonld)}</script>'
        f'</body></html>'
    )

    url = "https://www.watsons.co.th/th/watsons-fable-22/p/BP_323281"
    candidate = _watsons_candidate_from_html(url, html)

    assert candidate is not None
    assert candidate.current_price == 185
    assert candidate.original_price == 299
    assert candidate.raw_payload["source"] == "watsons_ng_state_detail"


def test_watsons_html_parser_falls_back_to_jsonld_when_state_missing():
    jsonld = {
        "@context": "https://schema.org",
        "@type": "Product",
        "name": "Generic Product",
        "offers": {
            "@type": "AggregateOffer",
            "lowPrice": 199,
            "highPrice": 259,
            "priceCurrency": "THB",
        },
    }
    html = (
        f'<html><body>'
        f'<script type="application/ld+json">{json.dumps(jsonld)}</script>'
        f'</body></html>'
    )
    candidate = _watsons_candidate_from_html(
        "https://www.watsons.co.th/th/generic/p/BP_999000", html
    )
    assert candidate is not None
    assert candidate.current_price == 199
    assert candidate.original_price == 259
    assert candidate.raw_payload["source"] == "watsons_jsonld_detail"


def test_watsons_search_picks_lowest_when_bundle_price_present():
    rows = _watsons_api_candidates(
        "garnier serum",
        {
            "products": [
                {
                    "name": "Garnier Sakura Glow Hyaluron Serum 30ml",
                    "code": "BP_555556",
                    "price": {"value": 399, "formattedValue": "฿399.00"},
                    "bundlePrice": {"value": 319, "formattedValue": "฿319.00"},
                    "brand": {"name": "Garnier"},
                    "images": [{"url": "/medias/bundle.jpg"}],
                }
            ]
        },
        limit=3,
    )

    assert len(rows) == 1
    assert rows[0].current_price == 319
    assert rows[0].original_price == 399
