from app.utils.text_normalization import normalize_text


def test_thai_body_wash_normalization_does_not_hang():
    assert normalize_text("ครีมอาบน้ำ") == "body wash"
