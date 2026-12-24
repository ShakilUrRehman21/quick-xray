from __future__ import annotations

from typing import Literal

from models import ParsedOrder
from parsers.base import BaseParser
from parsers.common import build_parsed_order
from parsers.normalizer import normalize_item_name

normalize_canonical_name = normalize_item_name


class BlinkitParser(BaseParser):
    platform: Literal["blinkit"] = "blinkit"

    def can_parse(self, text: str) -> bool:
        lower = text.lower()
        return any(marker in lower for marker in ("blinkit", "blink commerce", "grofers"))

    def parse(self, pdf_path: str, text: str, tables: list | None = None) -> ParsedOrder:
        return build_parsed_order(self.platform, "BLINKIT", pdf_path, text, tables)
