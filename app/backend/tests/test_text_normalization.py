from app.utils.text_normalization import normalize_text


def test_thai_body_wash_normalization_does_not_hang():
    assert normalize_text("ครีมอาบน้ำ") == "body wash"


def test_real_thai_body_wash_and_sunscreen_terms_normalize():
    assert normalize_text("\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33") == "body wash"
    assert normalize_text("\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23 50g") == "sunscreen biore 50g"


def test_problem_thai_store_terms_normalize_to_english_product_intents():
    assert normalize_text("\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d") == "hand soap"
    assert normalize_text("\u0e2a\u0e1a\u0e39\u0e48\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19") == "soap vaseline"
    assert normalize_text("\u0e2a\u0e33\u0e25\u0e35\u0e01\u0e49\u0e32\u0e19") == "cotton bud"
    assert normalize_text("\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19") == "cotton sheet"
    assert normalize_text(
        "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 \u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01"
    ) == "\u0e40\u0e2a\u0e37\u0e2d\u0e23\u0e49\u0e2d\u0e07\u0e44\u0e2b\u0e49 chili sauce"
