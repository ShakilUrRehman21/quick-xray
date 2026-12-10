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

_EMPTY_BRACKETS_RE = re.compile(r"\(\s*[,/-]*\s*\)|\[\s*[,/-]*\s*\]")
_MULTI_SPACE_RE = re.compile(r"\s+")


def normalize_item_name(raw_name: str) -> str:
    """Normalize a product name by lowercasing and stripping pack sizes/weights."""
    cleaned = raw_name.lower()
    cleaned = _PACK_SIZE_RE.sub(" ", cleaned)
    cleaned = _EMPTY_BRACKETS_RE.sub(" ", cleaned)
    cleaned = re.sub(r"\s*,\s*", " ", cleaned)
    cleaned = _MULTI_SPACE_RE.sub(" ", cleaned).strip(" -,:.")
    return cleaned
