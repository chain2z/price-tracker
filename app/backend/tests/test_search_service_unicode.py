import json

from app.utils.text_normalization import normalize_text


def test_thai_cache_key_json_uses_ascii_escape_without_hanging():
    key = json.dumps({"query": normalize_text("ครีมอาบน้ำ"), "stores": ["lotus"]})
    assert "body wash" in key
