from __future__ import annotations

from parsers.base import BaseParser
from parsers.blinkit import BlinkitParser
from parsers.swiggy import SwiggyParser
from parsers.zepto import ZeptoParser

PARSERS: list[BaseParser] = [
    BlinkitParser(),
    ZeptoParser(),
    SwiggyParser(),
]

__all__ = [
    "BaseParser",
    "BlinkitParser",
    "SwiggyParser",
    "ZeptoParser",
    "PARSERS",
]
