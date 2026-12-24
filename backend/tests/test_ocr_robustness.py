from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from parsers.blinkit import BlinkitParser  # noqa: E402
from validator import validate_order  # noqa: E402


def test_ocr_quantity_separator_joined_to_weight_unit():
    from parsers.common import parse_invoice_text
    items, *_ = parse_invoice_text("1. Amul Taaza Milk 500 mlx 1 33.00\n2. Tata Salt 1kgx 2 64.00\nBox 1 20.00")
    assert len(items) == 2
    assert items[0].raw_name == "Amul Taaza Milk 500 ml"
    assert items[0].total_price == 33
    assert items[1].raw_name == "Tata Salt 1kg"
    assert items[1].quantity == 2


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


def test_upload_rejects_non_pdf_and_oversized_files(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from fastapi.testclient import TestClient

    import db
    import main

    monkeypatch.setenv("DB_PATH", ":memory:")
    db.reset_memory_connection()
    db.init_db()

    with TestClient(main.app) as client:
        bad_resp = client.post(
            "/upload",
            files={"file": ("not_a_pdf.txt", b"hello world", "text/plain")},
        )
        assert bad_resp.status_code == 400
        assert "Unsupported or invalid file" in bad_resp.json()["detail"]

        monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 32)
        big_resp = client.post(
            "/upload",
            files={"file": ("big.pdf", b"%PDF-1.4 " + b"A" * 64, "application/pdf")},
        )
        assert big_resp.status_code == 413

    db.reset_memory_connection()


def test_extract_pdf_content_opens_pdf_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import pdfplumber
    from PIL import Image, ImageDraw
    from parsers import common

    img = Image.new("RGB", (900, 300), "white")
    draw = ImageDraw.Draw(img)
    draw.text((30, 40), "Blinkit Tax Invoice Order Id: BLK-900", fill="black", font_size=26)
    pdf_path = tmp_path / "once.pdf"
    img.save(pdf_path, "PDF")

    open_calls = 0
    real_open = pdfplumber.open

    def counting_open(*args, **kwargs):
        nonlocal open_calls
        open_calls += 1
        return real_open(*args, **kwargs)

    monkeypatch.setattr(pdfplumber, "open", counting_open)
    text, _tables = common.extract_pdf_content(str(pdf_path), "")
    assert open_calls == 1
    assert "blinkit" in text.lower()

@pytest.mark.parametrize("platform,header,orderid", [
    ("zepto", "Zepto Instant Delivery", "ZEP-MIXED"),
    ("swiggy", "Swiggy Instamart", "SWG-MIXED"),
])
def test_table_receipt_extracts_footer_fees_and_discount(monkeypatch, platform, header, orderid):
    from parsers import PARSERS, common
    parser = next(p for p in PARSERS if p.platform == platform)
    text = f"{header}\nOrder ID: {orderid}\nOrder Date: 10-Sep-2025\nPlatform Fee: 5.00\nDelivery Fee: 10.00\nCoupon Discount: 3.00\nGrand Total: 112.00"
    table = [["Product Name", "Quantity", "Amount"], ["Tata Salt 1 kg", "2", "100.00"], ["Total", "", "100.00"]]
    monkeypatch.setattr(common, "extract_pdf_content", lambda path, text: (text, [table]))
    order = parser.parse("", text)
    assert order.grand_total == 112
    assert order.discount == 3
    assert order.handling_fee == 5
    assert order.delivery_fee == 10
    assert len(order.line_items) == 1
    assert validate_order(order) == (True, 0.0)


def test_surge_delivery_and_percentages_use_correct_amount():
    text = "Blinkit\nOrder ID: BLK-FEES\nOrder Date: 10-Sep-2025\nTata Salt 1 kg x 1 100.00\nDelivery Surge Fee: 5.00\nCoupon 10%: 10.00\nGrand Total: 95.00\nTotal Items 1"
    order = BlinkitParser().parse("", text)
    assert order.surge_fee == 5
    assert order.delivery_fee == 0
    assert order.discount == 10
    assert order.grand_total == 95
    assert validate_order(order) == (True, 0.0)

def test_mixed_pdf_ocr_only_sparse_pages(monkeypatch):
    from parsers import common
    pages = ["Blinkit Order ID: BLK-MIXED Invoice Date: 10-Sep-2025", ""]
    calls = []
    def fake_ocr(path, indices=None):
        calls.append(indices)
        return "Tata Salt 1 kg x 1 28.00"
    monkeypatch.setattr(common, "_run_ocr_on_pdf", fake_ocr)
    result = common._resolve_sparse_pages("sample.pdf", pages)
    assert calls == [{1}]
    assert result.startswith("Blinkit")
    assert "Tata Salt" in result


@pytest.mark.parametrize("platform,header", [
    ("zepto", "Zepto Instant Delivery"),
    ("swiggy", "Swiggy Instamart"),
])
def test_ocr_flattened_item_table(platform, header):
    from parsers import PARSERS
    text = f"{header}\nOrder No: TEST-100\nDate: 10-Sep-2025\nProduct Quantity Rate Amount\nTata Salt 1 kg 2 28.00 56.00\nDelivery Address: 123 Example Road\nSubtotal: 56.00\nDelivery Fee: 4.00\nAmount Paid: 60.00"
    order = next(p for p in PARSERS if p.platform == platform).parse("", text)
    assert len(order.line_items) == 1
    assert order.delivery_fee == 4.00
    assert order.line_items[0].quantity == 2
    assert validate_order(order) == (True, 0.0)


def test_pack_unit_multipliers():
    from parsers.normalizer import extract_pack_unit, normalize_item_name
    assert extract_pack_unit("Milk 2 x 500 ml") == (1.0, "L")
    assert extract_pack_unit("Milk 500 ml (Pack of 2)") == (1.0, "L")
    assert extract_pack_unit("Milk 2" + chr(215) + "500 ml") == (1.0, "L")
    assert normalize_item_name("Milk 2x500 ml") == "milk"
