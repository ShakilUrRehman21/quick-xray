from __future__ import annotations

from typing import Literal

from models import ParsedOrder
from parsers.base import BaseParser
from parsers.common import (
    extract_pdf_content,
    parse_invoice_tables,
    parse_invoice_text,
    parse_order_date,
    parse_order_id,
)
from parsers.normalizer import normalize_item_name

normalize_canonical_name = normalize_item_name


class BlinkitParser(BaseParser):
    platform: Literal["blinkit"] = "blinkit"

    def can_parse(self, text: str) -> bool:
        lower = text.lower()
        return any(marker in lower for marker in ("blinkit", "blink commerce", "grofers"))

    def parse(self, pdf_path: str, text: str) -> ParsedOrder:
        extracted_text, tables = extract_pdf_content(pdf_path, text)
        order_id = parse_order_id(extracted_text, "BLINKIT")
        order_date = parse_order_date(extracted_text)

        line_items = []
        handling_fee = 0.0
        delivery_fee = 0.0
        surge_fee = 0.0
        tax = 0.0
        discount = 0.0
        subtotal: float | None = None
        grand_total: float | None = None

        if tables:
            parsed_table = parse_invoice_tables(tables)
            if parsed_table is not None:
                (
                    line_items,
                    handling_fee,
                    delivery_fee,
                    surge_fee,
                    tax,
                    grand_total,
                ) = parsed_table

        if not line_items:
            (
                line_items,
                handling_fee,
                delivery_fee,
                surge_fee,
                tax,
                discount,
                subtotal,
                grand_total,
            ) = parse_invoice_text(extracted_text)

        if subtotal is None:
            subtotal = round(sum(item.total_price for item in line_items), 2)

        if grand_total is None:
            grand_total = round(
                subtotal + handling_fee + delivery_fee + surge_fee + tax - discount,
                2,
            )

        return ParsedOrder(
            order_id=order_id,
            platform=self.platform,
            order_date=order_date,
            subtotal=round(subtotal, 2),
            handling_fee=round(handling_fee, 2),
            delivery_fee=round(delivery_fee, 2),
            surge_fee=round(surge_fee, 2),
            tax=round(tax, 2),
            discount=round(discount, 2),
            grand_total=round(grand_total, 2),
            line_items=line_items,
            needs_review=False,
            file_hash="",
        )
