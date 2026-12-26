from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from parsers.blinkit import BlinkitParser  # noqa: E402
from validator import validate_order  # noqa: E402


@pytest.mark.parametrize("brand", ["Blinkit", "Zepto"])
def test_grocery_table_recovers_joined_prices_and_pack_sizes(brand):
    from parsers import PARSERS

    receipt = f"""{brand}
Order Id: GROCERY-981
Order Date: 04-Jan-2025
Product Qty RateAmount
GreenTea200g325.7577.25
Hand Wash 500 ml 2120.25 240.50
Item Total 317.75
Bill Total 317.75"""
    parser = next(p for p in PARSERS if p.can_parse(brand))
    order = parser.parse("", receipt, [])
    assert [(i.raw_name, i.quantity, i.unit_price, i.total_price) for i in order.line_items] == [
        ("Green Tea 200 g", 3, 25.75, 77.25),
        ("Hand Wash 500 ml", 2, 120.25, 240.50),
    ]
    assert order.line_items[0].canonical_name == "green tea"
    assert validate_order(order)[0]


@pytest.mark.parametrize("row", [
    "Coffee 111.00 11.00",  # 1 x 11 or 11 x 1
    "Milk 350.00 149.99",  # one paisa short
    "Water 100.00 0.00",
    "Rice 450.00",
])
def test_uncertain_table_splits_are_not_used(row):
    from parsers.common import parse_invoice_text
    assert not parse_invoice_text("ProductQtyRateAmount\n" + row)[0]


def test_joined_prices_require_a_table_with_a_rate_and_stop_at_subtotal():
    from parsers.common import parse_invoice_text
    row = "Soap 235.00 70.00"
    assert not parse_invoice_text(row)[0]
    assert not parse_invoice_text("Product Qty Rate Amount\nSubtotal 50.00\n" + row)[0]
    items = parse_invoice_text("ProductQtyRateAmount\nSoap 12 3.7545.00")[0]
    assert [(i.quantity, i.unit_price, i.total_price) for i in items] == [(12, 3.75, 45)]


@pytest.mark.parametrize("second,uncertain", [
    (("42.75", .86), False),
    (("42.75", .51), True),
    (("12.75", .97), True),
])
def test_low_confidence_amount_requires_two_confirming_crops(monkeypatch, second, uncertain):
    from types import SimpleNamespace
    from PIL import Image
    from parsers import common

    def recognize(crops):
        assert len(crops) == 2
        return [("42.75", .83), second], None

    monkeypatch.setattr(common, "_get_ocr_engine", lambda: SimpleNamespace(text_recognizer=recognize))
    box = [[0, 0], [50, 0], [50, 16], [0, 16]]
    result = common._recheck_amounts([(box, "42.75", .53)], Image.new("L", (50, 16), 0))
    diagnostics = common.OCRDiagnostics()
    assert common._ocr_result_to_text(result, diagnostics) == "42.75"
    assert diagnostics.uncertain is uncertain


def test_ocr_quantity_separator_joined_to_weight_unit():
    from parsers.common import parse_invoice_text
    items, *_ = parse_invoice_text("1. Amul Taaza Milk 500 mlx 1 33.00\n2. Tata Salt 1kgx 2 64.00\nBox 1 20.00")
    assert len(items) == 2
    assert items[0].raw_name == "Amul Taaza Milk 500 ml"
    assert items[0].total_price == 33
    assert items[1].raw_name == "Tata Salt 1kg"
    assert items[1].quantity == 2


@pytest.mark.parametrize("item_row,subtotal,platform,delivery,tax", [
    ("Blue Berry Cheesecake Slice x 1 ₹199", "Item Total ₹199", "Platform fee with GST ₹17.98", "Delivery Fee (FREE with Swiggy One) | 1.6 kms 45 FREE", "Taxes ₹3.49"),
    ("Blue Berry Cheesecake Slice x1?199", "ItemTotal\n₹199", "PlatformfeewithGST\n17.98", "DeliveryFee(FREEwithSwiggyOne) 1.6 kms 45\nFREE", "Taxes\n3.49"),
    ("Blue Berry Cheesecake Slice x 1\n199", "Item Total 199", "Platform fee with GST 17.98", "Delivery Fee 45 FREE", "Taxes 3.49"),
])
def test_food_order_history_bill_layout(item_row, subtotal, platform, delivery, tax):
    from parsers.swiggy import SwiggyParser
    text = f"""ORDER #SYNTHETIC-321
Delivered, 1 Item, ₹71
Order delivered on October 23, 9:54 PM
BILL DETAILS
{item_row}
{subtotal}
Restaurant Packaging ₹10
{platform}
Discount Applied (OFFER) -₹159.20
{delivery}
{tax}
Paid Via Cash Bill Total ₹71
ALL CONVERSATION THREADS
Payment and billing related query 123
Discount query 100
"""
    order = SwiggyParser().parse("", text)
    assert order.receipt_number == "SYNTHETIC-321"
    assert len(order.line_items) == 1
    assert order.line_items[0].total_price == 199
    assert order.subtotal == 199
    assert order.handling_fee == 27.98
    assert order.delivery_fee == 0
    assert order.tax == 3.49
    assert order.discount == 159.20
    assert order.grand_total == 71
    assert order.needs_review
    assert "Receipt year missing" in order.review_reasons
    assert order.receipt_month_day == "10-23"
    assert validate_order(order) == (True, 0.27)


def test_month_first_date_requires_actual_year():
    from parsers.common import _receipt_date
    assert _receipt_date("OrderdeliveredonMay19,2:18PM") == (None, "05-19")
    assert _receipt_date("Order delivered on Feb 29, 1254PM") == (None, "02-29")
    assert _receipt_date("Order delivered on Feb 30, 1:54PM") == (None, None)
    assert _receipt_date("OrderdeliveredonJune5,2024,2:18PM")[0].year == 2024
    from parsers.common import parse_order_date
    assert parse_order_date("Order delivered on October 23, 9:54 PM")[1] is False
    date, known = parse_order_date("Order delivered on October 23, 2025, 9:54 PM")
    assert known and (date.year, date.month, date.day) == (2025, 10, 23)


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

@pytest.mark.parametrize("name,qty,pack,price,distance,delivery", [
    ("Noodles", 2, "12 Pieces", 362, "2.9 kms", 9),
    ("fruit salad", 1, "250 g", 114, "10.7 km", 12),
    ("MixedVegetables", 3, "6 pcs", 294, "1.2 kms", 5),
])
def test_bill_prices_are_independent_of_distance_and_pack(name, qty, pack, price, distance, delivery):
    from parsers.common import parse_invoice_text
    text = f"""BILL DETAILS
{name}x{qty} Rs {price}
{pack}
Item Total {price}
Delivery Fee with GST | {distance}
Rs {delivery}
Bill Total {price + delivery}"""
    items, _, fee, _, _, _, subtotal, grand = parse_invoice_text(text)
    assert len(items) == 1
    assert items[0].quantity == qty and pack in items[0].raw_name
    assert items[0].total_price == subtotal == price
    assert fee == delivery and grand == price + delivery


def test_missing_price_does_not_charge_distance():
    from parsers.swiggy import SwiggyParser
    order = SwiggyParser().parse("", """Swiggy
Order #EXAMPLE
Order Date: 10-Sep-2025
BILL DETAILS
Roll x 1 90
Delivery Fee with GST 10.7 kms
Bill Total 90""")
    assert order.delivery_fee == 0
    assert order.needs_review and any("Delivery price" in s for s in order.review_reasons)


def test_recover_missing_price_and_align_shifted_amount(monkeypatch):
    from parsers import common
    from PIL import Image, ImageDraw
    def box(x, y, text):
        return ([[x,y],[x+100,y],[x+100,y+24],[x,y+24]], text, .98)
    image = Image.new("RGB", (620, 470), "white")
    ImageDraw.Draw(image).text((565, 246), "8", font_size=22, fill="black")
    boxes = [box(20, 20, "BILL DETAILS"), box(20, 100, "Bread x 2"),
             box(490, 83, "R88"), box(20, 160, "Item Total"), box(490, 160, "?88"),
             box(20, 240, "Delivery fee 5.6 km"), box(20, 320, "Bill Total"), box(490, 320, "96")]
    class Engine:
        def text_recognizer(self, crops):
            assert len(crops) == 1
            return [("R8", .98)], 0
    monkeypatch.setattr(common, "_get_ocr_engine", lambda: Engine())
    text = common._ocr_result_to_text(common._align_bill_prices(boxes, image))
    items, _, fee, *_ = common.parse_invoice_text(text)
    assert items[0].total_price == 88 and fee == 8


def test_app_bill_promotions_membership_and_variants():
    from parsers.swiggy import SwiggyParser

    order = SwiggyParser().parse("", """Swiggy
BILL DETAILS
RiceBowl x2 300
Half (2 Pcs)
Soup x1 90
Qtr
Item Total 390
2 Months Plan Membership 15
Subscription Tax 2.50
PlatformFeeWithGST 8.252.75
DiscountApplied (SUMMER30) -30
ExtraDiscountForYou -20
Delivery Fee 30 FREE
Taxes 5
Paid Via Card Bill Total 365.25""")
    assert [row.raw_name for row in order.line_items] == ["Rice Bowl (Half (2 Pcs))", "Soup (Qtr)"]
    assert order.discount == 50
    assert order.handling_fee == 17.75
    assert order.tax == 7.5
    assert order.delivery_fee == 0
    assert order.grand_total == 365.25


def test_incomplete_bill_preserves_summary_and_does_not_charge_duration_or_coupon_code():
    from parsers.swiggy import SwiggyParser

    order = SwiggyParser().parse("", """Swiggy
Delivered, 2 Items, R135
BILL DETAILS
Soup x 2 120
Item Total 120
6 Months Plan
Discount Applied (SAVE55)
Reorder""")
    assert order.grand_total == 135
    assert order.discount == order.handling_fee == 0
    assert order.needs_review and any("summary" in reason for reason in order.review_reasons)


def test_order_history_layout_requires_multiple_signals():
    from parsers.swiggy import matches_order_history

    body = "BILL DETAILS\nSoup x1 100\nItem Total 100\nREORDER"
    assert not matches_order_history(body)
    assert matches_order_history("Order #123456 HELP\nDelivered, 1 Item, R100\nOrder delivered on June 5\n" + body)


def test_price_crop_requires_two_currency_bars():
    from parsers.common import _price_digits
    from PIL import Image, ImageDraw

    crop = Image.new("L", (24, 20), 255)
    draw = ImageDraw.Draw(crop)
    draw.rectangle((0, 0, 11, 1), fill=0)
    draw.line((10, 1, 1, 19), fill=0, width=2)
    draw.rectangle((16, 0, 22, 19), fill=0)
    assert _price_digits(crop) is None
    draw.rectangle((0, 6, 11, 7), fill=0)
    assert _price_digits(crop).width == 12
    # A curved bottom stroke belongs to a digit, even with two bars above it.
    draw.rectangle((0, 18, 9, 19), fill=0)
    assert _price_digits(crop) is None
