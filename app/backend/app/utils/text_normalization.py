import re
import unicodedata


MARKETING_FILLER = [
    "โปรโมชั่น",
    "โปร",
    "ลดราคา",
    "ซื้อ",
    "แถม",
    "ใหม่",
    "สูตร",
    "original",
    "sale",
]

BRAND_ALIASES = {
    "dove": ["โดฟ", "dove"],
    "nivea": ["นีเวีย", "nivea"],
    "colgate": ["คอลเกต", "colgate"],
    "biore": ["บิโอเร", "biore"],
    "l'oreal": ["ลอรีอัล", "loreal", "l'oreal"],
    "garnier": ["การ์นิเย่", "garnier"],
    "vaseline": ["วาสลีน", "vaseline", "vaslene"],
}

SEARCH_TERM_ALIASES = {
    "vaslene": "vaseline",
    "bodywash": "body wash",
    "body washer": "body wash",
    "washer": "wash",
    "shower cream": "body wash",
    "ครีมอาบน้ํา": "ครีมอาบน้ำ",
}


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value).lower()
    text = text.replace("ฯ", " ").replace("ๆ", " ")
    text = re.sub(r"[|_•·]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    for source, replacement in SEARCH_TERM_ALIASES.items():
        text = text.replace(source, replacement)
    for filler in MARKETING_FILLER:
        text = re.sub(rf"\b{re.escape(filler)}\b", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def detect_brand(value: str | None) -> str | None:
    text = normalize_text(value)
    for canonical, aliases in BRAND_ALIASES.items():
        if any(alias in text for alias in aliases):
            return canonical
    return None


def keyword_set(value: str | None) -> set[str]:
    text = normalize_text(value)
    return {token for token in re.split(r"\s+", text) if len(token) > 1}
