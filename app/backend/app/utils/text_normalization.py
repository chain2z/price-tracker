import re
import unicodedata


THAI_TEXT_RE = re.compile(r"[\u0e00-\u0e7f]")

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
    "shower gel": "body wash",
    "ครีมอาบน้ํา": "body wash",
    "ครีมอาบน้ำ": "body wash",
    "บอดี้วอช": "body wash",
    "บอดี้ วอช": "body wash",
    "สบู่เหลว": "body wash",
    "เจลอาบน้ำ": "body wash",
}


BRAND_ALIASES["dove"].append("\u0e42\u0e14\u0e1f")
BRAND_ALIASES["nivea"].append("\u0e19\u0e35\u0e40\u0e27\u0e35\u0e22")
BRAND_ALIASES["colgate"].append("\u0e04\u0e2d\u0e25\u0e40\u0e01\u0e15")
BRAND_ALIASES["biore"].append("\u0e1a\u0e34\u0e42\u0e2d\u0e40\u0e23")
BRAND_ALIASES["l'oreal"].append("\u0e25\u0e2d\u0e23\u0e35\u0e2d\u0e31\u0e25")
BRAND_ALIASES["garnier"].append("\u0e01\u0e32\u0e23\u0e4c\u0e19\u0e34\u0e40\u0e22\u0e48")
BRAND_ALIASES["vaseline"].append("\u0e27\u0e32\u0e2a\u0e25\u0e35\u0e19")

SEARCH_TERM_ALIASES.update(
    {
        "\u0e2a\u0e1a\u0e39\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d": " hand soap ",
        "\u0e2a\u0e1a\u0e39\u0e48\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d": " hand soap ",
        "\u0e42\u0e1f\u0e21\u0e25\u0e49\u0e32\u0e07\u0e21\u0e37\u0e2d": " foaming hand soap ",
        "\u0e2a\u0e33\u0e25\u0e35\u0e01\u0e49\u0e32\u0e19": " cotton bud ",
        "\u0e04\u0e31\u0e15\u0e15\u0e2d\u0e19\u0e1a\u0e31\u0e14": " cotton bud ",
        "\u0e2a\u0e33\u0e25\u0e35\u0e41\u0e1c\u0e48\u0e19": " cotton sheet ",
        "\u0e0b\u0e2d\u0e2a\u0e1e\u0e23\u0e34\u0e01": " chili sauce ",
        "\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33": " body wash ",
        "\u0e04\u0e23\u0e35\u0e21\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e4d\u0e32": " body wash ",
        "\u0e1a\u0e2d\u0e14\u0e35\u0e49\u0e27\u0e2d\u0e0a": " body wash ",
        "\u0e1a\u0e2d\u0e14\u0e35\u0e49 \u0e27\u0e2d\u0e0a": " body wash ",
        "\u0e2a\u0e1a\u0e39\u0e48\u0e40\u0e2b\u0e25\u0e27": " body wash ",
        "\u0e40\u0e08\u0e25\u0e2d\u0e32\u0e1a\u0e19\u0e49\u0e33": " body wash ",
        "\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14": " sunscreen ",
        "\u0e04\u0e23\u0e35\u0e21\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14": " sunscreen ",
        "\u0e42\u0e25\u0e0a\u0e31\u0e48\u0e19\u0e01\u0e31\u0e19\u0e41\u0e14\u0e14": " sunscreen ",
        "\u0e2a\u0e1a\u0e39\u0e48": " soap ",
        "\u0e2a\u0e1a\u0e39": " soap ",
        "\u0e2a\u0e33\u0e25\u0e35": " cotton ",
    }
)


def normalize_text(value: str | None) -> str:
    if not value:
        return ""
    has_thai = bool(THAI_TEXT_RE.search(value))
    text = value.lower() if has_thai else unicodedata.normalize("NFKC", value).lower()
    text = text.replace("ฯ", " ").replace("ๆ", " ")
    if has_thai:
        for char in ["|", "_", "•", "·"]:
            text = text.replace(char, " ")
        text = " ".join(text.split())
    else:
        text = re.sub(r"[|_•·]", " ", text)
        text = re.sub(r"\s+", " ", text).strip()
    for source, replacement in SEARCH_TERM_ALIASES.items():
        text = text.replace(source, replacement)
    for canonical, aliases in BRAND_ALIASES.items():
        for alias in aliases:
            if alias != canonical:
                text = text.replace(alias, f" {canonical} ")
    for filler in MARKETING_FILLER:
        if has_thai:
            text = text.replace(filler, " ")
        else:
            text = re.sub(rf"\b{re.escape(filler)}\b", " ", text)
    return " ".join(text.split()) if has_thai else re.sub(r"\s+", " ", text).strip()


def detect_brand(value: str | None) -> str | None:
    text = normalize_text(value)
    for canonical, aliases in BRAND_ALIASES.items():
        if any(alias in text for alias in aliases):
            return canonical
    return None


def keyword_set(value: str | None) -> set[str]:
    text = normalize_text(value)
    return {token for token in re.split(r"\s+", text) if len(token) > 1}
