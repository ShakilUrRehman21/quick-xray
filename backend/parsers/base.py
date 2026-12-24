from __future__ import annotations

from abc import ABC, abstractmethod

from models import ParsedOrder


class BaseParser(ABC):
    platform: str

    @abstractmethod
    def can_parse(self, text: str) -> bool:
        """Return True if this parser can handle the extracted PDF text."""

    @abstractmethod
    def parse(self, pdf_path: str, text: str, tables: list | None = None) -> ParsedOrder:
        """Parse the invoice PDF/text into a ParsedOrder."""
