from __future__ import annotations

import re
from typing import Literal

from models import ParsedOrder
from parsers.base import BaseParser
from parsers.common import build_parsed_order


def matches_order_history(text: str) -> bool:
    """Weak evidence for screenshots with no visible brand. Always require review."""
    compact = re.sub(r"\s+", "", text.lower())
    return bool(
        re.search(r"order#\d+helpdelivered,", compact)
        and re.search(r"orderdeliveredon.*billdetails.*itemtotal.*reorder$", compact)
    )


class SwiggyParser(BaseParser):
    platform: Literal["swiggy"] = "swiggy"

    def can_parse(self, text: str) -> bool:
        lower = text.lower()
        return any(
            marker in lower
            for marker in ("swiggy", "instamart", "bundl technologies")
        )

    def parse(self, pdf_path: str, text: str, tables: list | None = None) -> ParsedOrder:
        return build_parsed_order(self.platform, "SWIGGY", pdf_path, text, tables)
