import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ParsedSize:
    size_text: str
    size_value: float
    size_unit: str


UNIT_PATTERN = r"(ml|มล|l|ลิตร|g|กรัม|kg|กก|pcs|ชิ้น|pack|แพ็ค)"
SIZE_RE = re.compile(rf"(\d+(?:\.\d+)?)\s*{UNIT_PATTERN}", re.IGNORECASE)


def parse_size(value: str | None) -> ParsedSize | None:
    if not value:
        return None
    match = SIZE_RE.search(value)
    if not match:
        return None
    raw_amount = float(match.group(1))
    raw_unit = match.group(2).lower()
    if raw_unit in {"l", "ลิตร"}:
        size_value = raw_amount * 1000
        size_unit = "ml"
    elif raw_unit in {"ml", "มล"}:
        size_value = raw_amount
        size_unit = "ml"
    elif raw_unit in {"kg", "กก"}:
        size_value = raw_amount * 1000
        size_unit = "g"
    elif raw_unit in {"g", "กรัม"}:
        size_value = raw_amount
        size_unit = "g"
    elif raw_unit in {"pcs", "ชิ้น"}:
        size_value = raw_amount
        size_unit = "pcs"
    else:
        size_value = raw_amount
        size_unit = "pack"
    pretty_value = int(size_value) if size_value.is_integer() else size_value
    return ParsedSize(size_text=match.group(0), size_value=float(pretty_value), size_unit=size_unit)
