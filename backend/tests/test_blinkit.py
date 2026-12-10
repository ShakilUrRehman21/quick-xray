from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from parsers import PARSERS, BlinkitParser  # noqa: E402
from parsers.blinkit import normalize_canonical_name  # noqa: E402
from validator import validate_order  # noqa: E402

FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"


def test_blinkit_parser_registered() -> None:
    assert any(isinstance(p, BlinkitParser) for p in PARSERS)


def test_can_parse_blinkit_variants() -> None:
    parser = BlinkitParser()
    assert parser.can_parse("blinkit Tax Invoice") is True
    assert parser.can_parse("Sold By BLINK COMMERCE PRIVATE LIMITED") is True
    assert parser.can_parse("formerly known as Grofers India Private Limited") is True
    assert parser.can_parse("Zepto Instant Delivery Invoice") is False
    assert parser.can_parse("Swiggy Instamart Receipt") is False


def test_canonical_name_normalization() -> None:
    assert normalize_canonical_name("Amul Taaza Toned Milk 500 ml") == "amul taaza toned milk"
    assert normalize_canonical_name("Tata Salt 1 kg") == "tata salt"
    assert (
        normalize_canonical_name("Lay's Classic Salted Chips (Pack of 2)")
        == "lay's classic salted chips"
    )
    assert (
        normalize_canonical_name("GOBOULT X70 TWS Earbuds (Blue)(Box)(X70) (HSN-85183011)")
        == "goboult x70 tws earbuds (blue) (x70)"
    )


def test_parse_blinkit_gst_invoice_fixture() -> None:
    text = (FIXTURES_DIR / "blinkit_gst_invoice.txt").read_text(encoding="utf-8")
    parser = BlinkitParser()
    assert parser.can_parse(text) is True

    order = parser.parse("", text)
    assert order.platform == "blinkit"
    assert order.order_id == "1299195773"
    assert order.order_date.year == 2025
    assert order.order_date.month == 9
    assert order.order_date.day == 10
    assert len(order.line_items) == 1

    item = order.line_items[0]
    assert item.quantity == 1.0
    assert item.total_price == 677.12
    assert item.unit_price == 677.12
    assert "goboult x70 tws earbuds" in item.canonical_name

    assert order.tax == 121.88
    assert order.grand_total == 799.0

    is_valid, delta = validate_order(order)
    assert is_valid is True
    assert delta == 0.0
    assert order.needs_review is False


def test_image_only_pdf_uses_ocr_fallback(tmp_path: Path) -> None:
    from PIL import Image, ImageDraw
    from parsers.common import extract_text_from_pdf

    img = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(img)
    lines = [
        "blinkit Tax Invoice",
        "BLINK COMMERCE PRIVATE LIMITED",
        "Order Id: 1299195773",
        "Invoice Date: 10-Sep-2025",
        "1. Amul Taaza Toned Milk 500 ml x 2  54.00",
        "Handling Charge: 4.00",
        "Delivery Charge: 15.00",
        "Grand Total: 73.00",
    ]
    y = 40
    for line in lines:
        draw.text((40, y), line, fill="black", font_size=28)
        y += 60

    pdf_path = tmp_path / "scanned_blinkit.pdf"
    img.save(pdf_path, "PDF")

    extracted = extract_text_from_pdf(str(pdf_path))
    parser = BlinkitParser()
    assert parser.can_parse(extracted) is True
    order = parser.parse(str(pdf_path), extracted)
    assert order.platform == "blinkit"
    assert order.order_id == "1299195773"


def test_parse_blinkit_grocery_receipt_with_all_fees() -> None:
    text = (FIXTURES_DIR / "blinkit_grocery_receipt.txt").read_text(encoding="utf-8")
    parser = BlinkitParser()
    order = parser.parse("", text)

    assert order.order_id == "BLK-9948201"
    assert len(order.line_items) == 3
    assert [i.canonical_name for i in order.line_items] == [
        "amul taaza toned milk",
        "tata salt",
        "lay's classic salted chips",
    ]
    assert order.subtotal == 122.0
    assert order.handling_fee == 4.0
    assert order.delivery_fee == 15.0
    assert order.surge_fee == 10.0
    assert order.tax == 0.0
    assert order.discount == 15.0
    assert order.grand_total == 136.0

    is_valid, delta = validate_order(order)
    assert is_valid is True
    assert delta == 0.0
    assert order.needs_review is False


def test_image_only_pdf_uses_ocr_fallback(tmp_path: Path) -> None:
    from PIL import Image, ImageDraw
    from parsers.common import extract_text_from_pdf

    img = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(img)
    lines = [
        "blinkit Tax Invoice",
        "BLINK COMMERCE PRIVATE LIMITED",
        "Order Id: 1299195773",
        "Invoice Date: 10-Sep-2025",
        "1. Amul Taaza Toned Milk 500 ml x 2  54.00",
        "Handling Charge: 4.00",
        "Delivery Charge: 15.00",
        "Grand Total: 73.00",
    ]
    y = 40
    for line in lines:
        draw.text((40, y), line, fill="black", font_size=28)
        y += 60

    pdf_path = tmp_path / "scanned_blinkit.pdf"
    img.save(pdf_path, "PDF")

    extracted = extract_text_from_pdf(str(pdf_path))
    parser = BlinkitParser()
    assert parser.can_parse(extracted) is True
    order = parser.parse(str(pdf_path), extracted)
    assert order.platform == "blinkit"
    assert order.order_id == "1299195773"


def test_parse_blinkit_missing_optional_fees() -> None:
    text = (FIXTURES_DIR / "blinkit_no_surge_receipt.txt").read_text(encoding="utf-8")
    parser = BlinkitParser()
    order = parser.parse("", text)

    assert order.order_id == "BLK-9948202"
    assert len(order.line_items) == 2
    assert order.handling_fee == 4.0
    assert order.delivery_fee == 0.0
    assert order.surge_fee == 0.0
    assert order.tax == 0.0
    assert order.discount == 0.0
    assert order.grand_total == 129.0

    is_valid, delta = validate_order(order)
    assert is_valid is True
    assert delta == 0.0
    assert order.needs_review is False


def test_image_only_pdf_uses_ocr_fallback(tmp_path: Path) -> None:
    from PIL import Image, ImageDraw
    from parsers.common import extract_text_from_pdf

    img = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(img)
    lines = [
        "blinkit Tax Invoice",
        "BLINK COMMERCE PRIVATE LIMITED",
        "Order Id: 1299195773",
        "Invoice Date: 10-Sep-2025",
        "1. Amul Taaza Toned Milk 500 ml x 2  54.00",
        "Handling Charge: 4.00",
        "Delivery Charge: 15.00",
        "Grand Total: 73.00",
    ]
    y = 40
    for line in lines:
        draw.text((40, y), line, fill="black", font_size=28)
        y += 60

    pdf_path = tmp_path / "scanned_blinkit.pdf"
    img.save(pdf_path, "PDF")

    extracted = extract_text_from_pdf(str(pdf_path))
    parser = BlinkitParser()
    assert parser.can_parse(extracted) is True
    order = parser.parse(str(pdf_path), extracted)
    assert order.platform == "blinkit"
    assert order.order_id == "1299195773"
