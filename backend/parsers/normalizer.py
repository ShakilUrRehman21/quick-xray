from __future__ import annotations

import re

_PACK_SIZE_RE = re.compile(
    r"""
    (?:\(\s*hsn[-\s:]*\d+\s*\))
    |(?:\bhsn[-\s:]*\d+\b)
    |(?:\b(?:pack|set|combo|box)\s+of\s+\d+\b)
    |(?:\b\d+(?:\.\d+)?\s*(?:ml|l|ltr|litre|litres|liter|liters|g|gm|gms|gram|grams|kg|kgs|mg|pcs|pc|pieces|piece|units|unit|pack|packs|pouch|pouches|bottles|bottle|sachets|sachet|tabs|tab|capsules|capsule)\b)
    |(?:\b(?:x\s+\d+|\d+\s*x)\b)
    |(?:\(\s*box\s*\))
    """,
    re.IGNORECASE | re.VERBOSE,
)

_UNIT_EXTRACT_RE = re.compile(
    r"""
    (?:pack|set|combo|box)\s+of\s+(?P<pack_count>\d+)
    |(?P<qty>\d+(?:\.\d+)?)\s*(?P<unit>ml|l|ltr|litre|litres|liter|liters|mg|kg|kgs|g|gm|gms|gram|grams|pcs|pc|pieces|piece|units|unit)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)

_EMPTY_BRACKETS_RE = re.compile(r"\(\s*[,/-]*\s*\)|\[\s*[,/-]*\s*\]")
_MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_item_name(raw_name: str) -> str:
    """Normalize a product name by lowercasing and stripping pack sizes/weights."""
    cleaned = raw_name.lower().replace("×", "x")
    cleaned = re.sub(r"\b\d+\s*x\s*(?=\d)", " ", cleaned)
    cleaned = _PACK_SIZE_RE.sub(" ", cleaned)
    cleaned = _EMPTY_BRACKETS_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s*,\s*", " ", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip(" -,:.")
    return cleaned


def extract_pack_unit(raw_name: str) -> tuple[float, str]:
    """Extract normalized pack size in standard base units (L, kg, pc, or unit)."""
    matches = list(_UNIT_EXTRACT_RE.finditer(raw_name))
    match = next((m for m in matches if m.group("qty")), matches[0] if matches else None)
    if not match:
        return 1.0, "unit"

    if match.group("pack_count"):
        count = float(match.group("pack_count"))
        return (count if count > 0 else 1.0), "pc"

    qty = float(match.group("qty"))
    prefix = re.search(r"(\d+)\s*[xX×]\s*$", raw_name[:match.start()])
    suffix = re.match(r"\s*[xX×]\s*(\d+)\b", raw_name[match.end():])
    if prefix or suffix:
        qty *= float((prefix or suffix).group(1))
    else:
        count = next((m.group("pack_count") for m in matches if m.group("pack_count")), None)
        if count:
            qty *= float(count)
    if qty <= 0:
        return 1.0, "unit"

    unit = match.group("unit").lower()
    if unit == "ml":
        return qty / 1000.0, "L"
    if unit in ("l", "ltr", "liter", "liters", "litre", "litres"):
        return qty, "L"
    if unit == "mg":
        return qty / 1_000_000.0, "kg"
    if unit in ("g", "gm", "gms", "gram", "grams"):
        return qty / 1000.0, "kg"
    if unit in ("kg", "kgs"):
        return qty, "kg"
    return qty, "pc"
