from __future__ import annotations

from typing import Literal

from models import ParsedOrder
from parsers.base import BaseParser
from parsers.common import build_parsed_order


class ZeptoParser(BaseParser):
    platform: Literal["zepto"] = "zepto"

    def can_parse(self, text: str) -> bool:
        lower = text.lower()
        return any(marker in lower for marker in ("zepto", "kiranakart", "zeptonow"))

    def parse(self, pdf_path: str, text: str, tables: list | None = None) -> ParsedOrder:
        return build_parsed_order(self.platform, "ZEPTO", pdf_path, text, tables)
