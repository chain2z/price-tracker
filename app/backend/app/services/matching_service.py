from dataclasses import dataclass
import re

from rapidfuzz import fuzz

from app.adapters.base import ProductCandidateRaw
from app.utils.size_parser import ParsedSize, parse_size
from app.utils.text_normalization import detect_brand, keyword_set, normalize_text


THAI_TEXT_RE = re.compile(r"[\u0e00-\u0e7f]")


@dataclass
class ScoredCandidate:
    raw: ProductCandidateRaw
    normalized_title: str
    size: ParsedSize | None
    match_score: float
    match_reason: str


def _contains_thai(*values: str) -> bool:
    return any(THAI_TEXT_RE.search(value or "") for value in values)


def _safe_token_set_ratio(left: str, right: str) -> float:
    if _contains_thai(left, right):
        left_tokens = {token for token in re.split(r"\s+", left) if token}
        right_tokens = {token for token in re.split(r"\s+", right) if token}
        if not left_tokens:
            return 0
        overlap = len(left_tokens & right_tokens) / len(left_tokens) * 100
        if left and left in right:
            return max(overlap, 92)
        return overlap
    return fuzz.token_set_ratio(left, right)


def _brand_score(query_brand: str | None, candidate_brand: str | None, title: str) -> float:
    detected = candidate_brand or detect_brand(title)
    if not query_brand and not detected:
        return 50
    if query_brand and detected and query_brand == detected:
        return 100
    if query_brand and detected:
        return fuzz.ratio(query_brand, detected)
    return 30


def _size_score(query_size: ParsedSize | None, candidate_size: ParsedSize | None) -> float:
    if not query_size:
        return 70
    if not candidate_size:
        return 35
    if query_size.size_unit != candidate_size.size_unit:
        return 20
    diff = abs(query_size.size_value - candidate_size.size_value)
    if diff == 0:
        return 100
    tolerance = max(query_size.size_value * 0.15, 1)
    return max(0, 100 - (diff / tolerance) * 60)


def _keyword_overlap(query: str, title: str) -> float:
    q = keyword_set(query)
    t = keyword_set(title)
    if not q:
        return 0
    return len(q & t) / len(q) * 100


def _product_intent(value: str) -> str | None:
    text = normalize_text(value)
    if "hand soap" in text or "hand wash" in text:
        return "hand_soap"
    if "body wash" in text:
        return "body_wash"
    if "sunscreen" in text:
        return "sunscreen"
    if "chili sauce" in text or "chilli sauce" in text or "sriracha" in text:
        return "chili_sauce"
    if "cotton bud" in text or "cotton swab" in text:
        return "cotton_bud"
    if "cotton pad" in text or "cotton sheet" in text:
        return "cotton_flat"
    return None


def _reason(name_score: float, size_score: float, query_size: ParsedSize | None, overall_score: float) -> str:
    if (name_score >= 75 or overall_score >= 78 or (name_score >= 50 and overall_score >= 70)) and (not query_size or size_score >= 90):
        return "ชื่อสินค้าใกล้เคียงมาก และขนาดตรงกัน"
    if name_score >= 60 and query_size and size_score < 80:
        return "ชื่อสินค้าใกล้เคียง แต่ขนาดต่างจากที่ค้นหา"
    return "พบสินค้าที่เกี่ยวข้อง แต่ความมั่นใจยังไม่สูง"


def score_candidate(query: str, candidate: ProductCandidateRaw, category: str | None = None) -> ScoredCandidate:
    normalized_query = normalize_text(query)
    normalized_title = normalize_text(candidate.title)
    scoring_text = candidate.raw_payload.get("matching_text") if isinstance(candidate.raw_payload, dict) else None
    scoring_text = scoring_text or candidate.title
    normalized_scoring_text = normalize_text(scoring_text)
    query_size = parse_size(query)
    candidate_size = parse_size(candidate.size_text or scoring_text)
    query_brand = detect_brand(query)
    name_score = _safe_token_set_ratio(normalized_query, normalized_scoring_text)
    brand_score = _brand_score(query_brand, candidate.brand, scoring_text)
    size_score = _size_score(query_size, candidate_size)
    keyword_score = _keyword_overlap(query, scoring_text)
    category_score = 100 if category and candidate.category == category else 60 if category else 75
    weighted = (
        name_score * 0.45
        + brand_score * 0.20
        + size_score * 0.20
        + keyword_score * 0.10
        + category_score * 0.05
    )
    return ScoredCandidate(
        raw=candidate,
        normalized_title=normalized_title,
        size=candidate_size,
        match_score=round(weighted, 2),
        match_reason=_reason(name_score, size_score, query_size, weighted),
    )


def _has_search_relevance(query: str, scored: ScoredCandidate) -> bool:
    scoring_text = scored.raw.raw_payload.get("matching_text") if isinstance(scored.raw.raw_payload, dict) else None
    scoring_text = scoring_text or scored.raw.title
    query_intent = _product_intent(query)
    candidate_intent = _product_intent(scoring_text)
    if query_intent and candidate_intent and query_intent != candidate_intent:
        return False
    query_brand = detect_brand(query)
    candidate_brand = scored.raw.brand or detect_brand(scoring_text)
    if query_brand and candidate_brand == query_brand:
        return True
    if _keyword_overlap(query, scoring_text) > 0:
        return True
    if scored.match_score >= 45:
        return True
    return False


def score_and_sort_candidates(query: str, candidates: list[ProductCandidateRaw], category: str | None = None, limit: int = 3) -> list[ScoredCandidate]:
    scored = [score_candidate(query, candidate, category) for candidate in candidates]
    relevant = [item for item in scored if _has_search_relevance(query, item)]
    return sorted(relevant, key=lambda item: item.match_score, reverse=True)[:limit]


def top_match_score(query: str, candidates: list[ProductCandidateRaw], category: str | None = None) -> float:
    scored = score_and_sort_candidates(query, candidates, category, limit=1)
    return scored[0].match_score if scored else 0.0
