from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from parsers.blinkit import BlinkitParser  # noqa: E402
from validator import validate_order  # noqa: E402


def test_wrapped_gst_ocr_text_stitches_description_and_date() -> None:
    ocr_text = """
    blinkit Tax Invoice
    Order Id : 1299195773
    Invoice
    Date : 10-Sep-2025
    1 890 GOBOULT X70 4999.00 4200.00 1 677.12 9.00 60.94 9.00 60.94 0.00 0.00 799.00
    613
    TWS Earbuds
    (Blue)(Box)(X70)
    (HSN-85183011)
    Total 1 60.94 60.94 799.00
    """
    parser = BlinkitParser()
    order = parser.parse("", ocr_text)

    assert order.order_id == "1299195773"
    assert order.order_date.year == 2025
    assert order.order_date.month == 9
    assert order.order_date.day == 10
    assert len(order.line_items) == 1
    assert "TWS Earbuds" in order.line_items[0].raw_name
    assert order.line_items[0].canonical_name == "goboult x70 tws earbuds (blue) (x70)"
    assert order.grand_total == 799.0
    assert order.needs_review is False

    is_valid, delta = validate_order(order)
    assert is_valid is True
    assert delta == 0.0


def test_missing_order_id_generates_unique_id_and_flags_review() -> None:
    text = """
    Blinkit Order Summary
    Order Date: 15-Nov-2025
    1. Amul Taaza Toned Milk 500 ml x 2  54.00
    Grand Total: 54.00
    """
    parser = BlinkitParser()
    order1 = parser.parse("", text)
    order2 = parser.parse("", text)

    assert order1.order_id.startswith("BLINKIT-REVIEW-")
    assert order2.order_id.startswith("BLINKIT-REVIEW-")
    assert order1.order_id != order2.order_id
    assert order1.needs_review is True

    is_valid, _ = validate_order(order1)
    assert is_valid is True
    assert order1.needs_review is True


def test_missing_order_date_or_grand_total_flags_review() -> None:
    parser = BlinkitParser()

    no_date = """
    Blinkit Order Summary
    Order Id: BLK-701
    1. Tata Salt 1 kg x 1  28.00
    Grand Total: 28.00
    """
    order_no_date = parser.parse("", no_date)
    assert order_no_date.needs_review is True

    no_total = """
    Blinkit Order Summary
    Order Id: BLK-702
    Order Date: 15-Nov-2025
    1. Tata Salt 1 kg x 1  28.00
    """
    order_no_total = parser.parse("", no_total)
    assert order_no_total.needs_review is True
    is_valid, _ = validate_order(order_no_total)
    assert is_valid is True
    assert order_no_total.needs_review is True
