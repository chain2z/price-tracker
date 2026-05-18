import pytest

from app.adapters.base import ProductCandidateRaw
from app.adapters.browser_search import (
    SearchPageConfig,
    browser_search_query,
    build_search_url,
    dedupe_candidates,
    raw_search_item_to_candidate,
    walk_json_for_candidates,
    select_top_candidates,
)


def _candidate(title: str, price: float = 99) -> ProductCandidateRaw:
    return ProductCandidateRaw(
        store_slug="lotus",
        store_name="Lotus's",
        title=title,
        product_url=f"https://example.test/{title.replace(' ', '-')}",
        current_price=price,
    )


def test_search_url_builders_encode_spaces_as_percent_20():
    assert build_search_url("https://www.lotuss.com/th/search/{query}?sort=relevance:DESC", "vaseline body wash") == (
        "https://www.lotuss.com/th/search/vaseline%20body%20wash?sort=relevance:DESC"
    )
    assert build_search_url("https://www.bigc.co.th/search?q={query}", "vaseline body wash") == (
        "https://www.bigc.co.th/search?q=vaseline%20body%20wash"
    )
    assert build_search_url(
        "https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
        "vaseline body wash",
    ) == "https://www.watsons.co.th/th/search?text=vaseline%20body%20wash&useDefaultSearch=false&brandRedirect=true"


def test_browser_search_query_keeps_thai_body_wash_intent_for_official_search():
    assert browser_search_query("ครีมอาบน้ำ") == "ครีมอาบน้ำ"
    assert browser_search_query("วาสลีน ครีมอาบน้ำ") == "วาสลีน ครีมอาบน้ำ"


def test_browser_search_query_keeps_real_thai_store_terms_for_official_search():
    assert browser_search_query("\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33") == "\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33"
    assert browser_search_query("\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19 \u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33") == "\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19 \u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33"
    assert browser_search_query("\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23 50g") == "\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23 50g"
    assert browser_search_query("\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d") == "\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d"
    assert browser_search_query("\u0e2a\u0e1a\u0e39\u0e48\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19") == "\u0e2a\u0e1a\u0e39\u0e48\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19"
    assert browser_search_query("\u0e2a\u0e33\u0e25\u0e35\u0e01\u0e49\u0e32\u0e19") == "\u0e2a\u0e33\u0e25\u0e35\u0e01\u0e49\u0e32\u0e19"
    assert browser_search_query("\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19") == "\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19"
    assert browser_search_query(
        "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"
    ) == "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"


def test_raw_search_item_maps_to_product_candidate():
    config = SearchPageConfig(
        store_slug="bigc",
        store_name="Big C Thailand",
        url_template="https://www.bigc.co.th/search?q={query}",
        source_label="bigc_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.bigc.co.th/product/vaseline-body-wash-450ml",
            "image_url": "https://img.example.test/product.jpg",
            "raw_name": "Vaseline Body Wash 450ml",
            "raw_text": "Vaseline Body Wash 450ml ฿129.00 ฿159.00",
            "search_url": "https://www.bigc.co.th/search?q=vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Body Wash 450ml"
    assert row.current_price == 129
    assert row.original_price == 159
    assert row.size_text == "450ml"
    assert row.raw_payload["source"] == "bigc_playwright_search"


def test_tops_url_title_maps_to_clean_english_name():
    config = SearchPageConfig(
        store_slug="tops",
        store_name="Tops Thailand",
        url_template="https://www.tops.co.th/th/search/{query}",
        source_label="tops_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.tops.co.th/th/vaseline-body-wash-healthy-bright-400ml-pack-2-8851932434508",
            "image_url": "https://img.example.test/product.jpg",
            "raw_name": "วาสลีนครีมอาบน้ำเฮลธี้ไบร์ท 400มล. แพค 2",
            "raw_text": "วาสลีนครีมอาบน้ำเฮลธี้ไบร์ท 400มล. แพค 2 ฿199.00 /แพค",
            "search_url": "https://www.tops.co.th/th/search/vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Body Wash Healthy Bright 400ml Pack 2"
    assert row.current_price == 199
    assert row.size_text == "400ml"


def test_tops_card_text_maps_price_and_keeps_url_title():
    config = SearchPageConfig(
        store_slug="tops",
        store_name="Tops Thailand",
        url_template="https://www.tops.co.th/th/search/{query}",
        source_label="tops_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.tops.co.th/th/vaseline-body-wash-smooth-glow-425ml-8851932459754",
            "image_url": "",
            "raw_name": "วาสลีนครีมอาบน้ำบอดี้วอชสมูทโกลว์ 425มล. สหรัฐอเมริกา",
            "raw_text": "เพิ่ม วาสลีนครีมอาบน้ำบอดี้วอชสมูทโกลว์ 425มล. สหรัฐอเมริกา ฿159.00 /ขวด",
            "search_url": "https://www.tops.co.th/th/search/vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Body Wash Smooth Glow 425ml"
    assert row.current_price == 159
    assert row.raw_payload["source"] == "tops_playwright_search"


def test_tops_prime_badge_uses_product_url_title():
    config = SearchPageConfig(
        store_slug="tops",
        store_name="Tops Thailand",
        url_template="https://www.tops.co.th/th/search/{query}",
        source_label="tops_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.tops.co.th/th/biore-uv-aqua-rich-watery-essence-lotion-sunscreen-spf50-50g-8851818225954",
            "image_url": "",
            "raw_name": "Tops Prime Only!",
            "raw_text": "Tops Prime Only! Biore UV Aqua Rich Watery Essence Lotion Sunscreen SPF50 50g \u0e3f356 \u0e3f420",
            "search_url": "https://www.tops.co.th/th/search/biore%20sunscreen",
        },
    )

    assert row is not None
    assert row.title == "Biore UV Aqua Rich Watery Essence Lotion Sunscreen Spf50 50g"
    assert row.current_price == 356


def test_konvy_rating_and_discount_text_are_removed_from_title():
    config = SearchPageConfig(
        store_slug="konvy",
        store_name="Konvy",
        url_template="https://www.konvy.com/list/?title={query}",
        source_label="konvy_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.konvy.com/vaseline/vaseline-body-wash-luminous-glow-glutaglow-10x-niacinamide-425ml-93335.html",
            "image_url": "https://img.example.test/product.jpg",
            "raw_name": "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml 4.9 / 5.0 ฿129 -19%",
            "raw_text": "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml 4.9 / 5.0 ฿129 -19%",
            "search_url": "https://www.konvy.com/list/?title=vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Body Wash Luminous Glow Glutaglow 10X Niacinamide 425ml"
    assert row.current_price == 129


def test_konvy_leading_free_promo_badge_is_removed_from_title():
    config = SearchPageConfig(
        store_slug="konvy",
        store_name="Konvy",
        url_template="https://www.konvy.com/list/?title={query}",
        source_label="konvy_playwright_search",
    )
    row = raw_search_item_to_candidate(
        config,
        {
            "product_url": "https://www.konvy.com/vaseline/vaseline-skin-expert-plus-healthy-bright-body-wash-%5b400ml-x-2pcs%5d-93333.html",
            "image_url": "https://img.example.test/product.jpg",
            "raw_name": "\u0e1f\u0e23\u0e35 Vaseline Skin Expert Plus Healthy Bright Body Wash [400ml x 2pcs]",
            "raw_text": "\u0e1f\u0e23\u0e35 Vaseline Skin Expert Plus Healthy Bright Body Wash [400ml x 2pcs] 4.9 / 5.0 \u0e3f179 -10%",
            "search_url": "https://www.konvy.com/list/?title=vaseline%20body%20wash",
        },
    )

    assert row is not None
    assert row.title == "Vaseline Skin Expert Plus Healthy Bright Body Wash [400ml x 2pcs]"
    assert row.current_price == 179


def test_watsons_json_product_maps_to_candidate_with_price_and_url():
    config = SearchPageConfig(
        store_slug="watsons",
        store_name="Watsons Thailand",
        url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
        source_label="watsons_playwright_search",
    )

    rows = walk_json_for_candidates(
        config,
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
        "api-fetch:test",
        "https://www.watsons.co.th/th/search?text=vaseline",
    )

    assert len(rows) == 1
    assert rows[0].store_slug == "watsons"
    assert rows[0].title == "Vaseline Gluta-Hya Serum Burst Body Wash 450ml"
    assert rows[0].product_url == "https://www.watsons.co.th/th/p/BP_123456"
    assert rows[0].current_price == 199
    assert rows[0].original_price == 259
    assert rows[0].brand == "Vaseline"


def test_watsons_json_ignores_query_reference_without_product_data():
    config = SearchPageConfig(
        store_slug="watsons",
        store_name="Watsons Thailand",
        url_template="https://www.watsons.co.th/th/search?text={query}&useDefaultSearch=false&brandRedirect=true",
        source_label="watsons_playwright_search",
    )

    rows = walk_json_for_candidates(
        config,
        {
            "products": [
                {
                    "name": "ยาสีฟัน",
                    "code": "041501",
                },
                {
                    "name": "สปาร์คเคิล ยาสีฟัน ไวท์ 120 กรัม",
                    "code": "BP_209927",
                    "price": {"value": 125},
                    "images": [{"url": "/medias/toothpaste.jpg"}],
                },
            ]
        },
        "network-json:test",
        "https://www.watsons.co.th/th/search?text=%E0%B8%A2%E0%B8%B2%E0%B8%AA%E0%B8%B5%E0%B8%9F%E0%B8%B1%E0%B8%99",
    )

    assert [row.title for row in rows] == ["สปาร์คเคิล ยาสีฟัน ไวท์ 120 กรัม"]


def test_watsons_dedupe_merges_slug_and_short_bp_urls():
    rich = ProductCandidateRaw(
        store_slug="watsons",
        store_name="Watsons Thailand",
        title="สปาร์คเคิล ยาสีฟัน ไวท์ 120 กรัม",
        product_url="https://www.watsons.co.th/sparkle-toothpaste/p/BP_209927",
        current_price=125,
        image_url="https://medias.watsons.co.th/publishing/WTCTH-209927-front-prodcat.png",
    )
    sparse = ProductCandidateRaw(
        store_slug="watsons",
        store_name="Watsons Thailand",
        title="สปาร์คเคิล ยาสีฟัน ไวท์ 120 กรัม",
        product_url="https://www.watsons.co.th/th/p/BP_209927",
        current_price=125,
    )

    rows = dedupe_candidates([sparse, rich])

    assert rows == [rich]


def test_select_top_candidates_returns_at_most_three_relevant_rows():
    rows = select_top_candidates(
        "vaseline body wash",
        [
            _candidate("Jasmine Rice 5kg"),
            _candidate("Vaseline Body Wash 450ml", 129),
            _candidate("Vaseline Healthy White Bodywash 450ml", 119),
            _candidate("Vaseline Body Cream 250ml", 159),
            _candidate("Vaseline Lotion 400ml", 189),
        ],
        limit=3,
    )

    assert len(rows) == 3
    assert all("Vaseline" in row.title for row in rows)


def test_thai_body_wash_query_prefers_shower_products_not_sunscreen():
    rows = select_top_candidates(
        "ครีมอาบน้ำ",
        [
            _candidate("Biore UV Aqua Rich Sunscreen 50g", 299),
            _candidate("Vaseline Body Wash Gluta-Hya 425ml", 179),
            _candidate("สบู่เหลวอาบน้ำ 450ml", 99),
            _candidate("Nivea Body Lotion 400ml", 189),
        ],
        limit=3,
    )

    assert rows
    assert all("Sunscreen" not in row.title for row in rows)
    assert rows[0].title in {"Vaseline Body Wash Gluta-Hya 425ml", "สบู่เหลวอาบน้ำ 450ml"}


def test_problem_thai_queries_match_english_store_titles():
    hand_soap_rows = select_top_candidates(
        "\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d",
        [
            _candidate("Vaseline Body Lotion 400ml", 189),
            _candidate("Kirei Kirei Foaming Hand Soap 200ml", 51),
            _candidate("Hygienist Foaming Hand Wash 250ml Bottle", 189),
        ],
        limit=3,
    )
    cotton_rows = select_top_candidates(
        "\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19",
        [
            _candidate("Evergreen Cotton Pads Silky Smooth 120 Ea", 70),
            _candidate("Evergreen Cotton Sheet 100 Sheets", 55),
            _candidate("Ambulance Cotton Bud Bottle 100 Pcs", 55),
            _candidate("Karisma Round Cotton Pad 80 Pads", 70),
        ],
        limit=3,
    )

    assert len(hand_soap_rows) == 2
    assert all("Hand" in row.title for row in hand_soap_rows)
    assert len(cotton_rows) == 3
    assert all("Cotton Bud" not in row.title for row in cotton_rows)


def test_matching_uses_scraper_context_without_polluting_display_title():
    rows = select_top_candidates(
        "ครีมอาบน้ำ",
        [
            _candidate("Biore UV Aqua Rich Sunscreen 50g", 299),
            ProductCandidateRaw(
                store_slug="lotus",
                store_name="Lotus's",
                title="วาสลีน เฮลธี้ไบรท์400มล.ถุงเติม 1+1",
                product_url="https://www.lotuss.com/th/product/52468916",
                current_price=129,
                raw_payload={"matching_text": "วาสลีน เฮลธี้ไบรท์ body wash ครีมอาบน้ำ 400ml"},
            ),
        ],
        limit=3,
    )

    assert len(rows) == 1
    assert rows[0].title == "วาสลีน เฮลธี้ไบรท์400มล.ถุงเติม 1+1"

