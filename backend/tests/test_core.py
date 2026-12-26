from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import duckdb
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import main  # noqa: E402
from models import LineItem, ParsedOrder  # noqa: E402
from parsers.base import BaseParser  # noqa: E402
from validator import validate_order  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_memory_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_PATH", ":memory:")
    db.reset_memory_connection()
    db.init_db()
    yield
    db.reset_memory_connection()


def _make_order(
    order_id: str = "ORD-1001",
    file_hash: str = "abc123",
    grand_total: float = 215.0,
) -> ParsedOrder:
    return ParsedOrder(
        order_id=order_id,
        platform="blinkit",
        order_date=datetime(2026, 12, 1, 10, 30, tzinfo=timezone.utc),
        subtotal=200.0,
        handling_fee=5.0,
        delivery_fee=15.0,
        surge_fee=0.0,
        tax=5.0,
        discount=10.0,
        grand_total=grand_total,
        line_items=[
            LineItem(name="Milk 1L", quantity=2, unit_price=50.0, total_price=100.0),
            LineItem(name="Bread", quantity=2, unit_price=50.0, total_price=100.0),
        ],
        needs_review=False,
        file_hash=file_hash,
    )


def test_db_initialization_creates_tables() -> None:
    with db.get_connection() as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'main'"
            ).fetchall()
        }
    assert "orders" in tables
    assert "line_items" in tables


def test_duplicate_file_hash_rejected_in_db() -> None:
    order1 = _make_order(order_id="ORD-1", file_hash="dup-hash")
    order2 = _make_order(order_id="ORD-2", file_hash="dup-hash")

    db.insert_order(order1)
    assert db.file_hash_exists("dup-hash") is True

    with pytest.raises(duckdb.ConstraintException):
        db.insert_order(order2)


def test_duplicate_file_hash_rejected_on_upload(monkeypatch: pytest.MonkeyPatch) -> None:
    existing = _make_order(order_id="ORD-EXISTING", file_hash="")
    pdf_bytes = b"%PDF-1.4 fake invoice content"
    import hashlib

    existing.file_hash = hashlib.sha256(pdf_bytes).hexdigest()
    db.insert_order(existing)

    with TestClient(main.app) as client:
        response = client.post(
            "/upload",
            files={"file": ("invoice.pdf", pdf_bytes, "application/pdf")},
        )

    assert response.status_code == 409
    assert "Duplicate" in response.json()["detail"]


def test_validator_passing_exact_and_within_tolerance() -> None:
    exact_order = _make_order(grand_total=215.0)
    is_valid, delta = validate_order(exact_order)
    assert is_valid is True
    assert delta == 0.0
    assert exact_order.needs_review is False

    tolerant_order = _make_order(grand_total=215.75)
    is_valid_tol, delta_tol = validate_order(tolerant_order)
    assert is_valid_tol is True
    assert delta_tol == -0.75
    assert tolerant_order.needs_review is False


def test_validator_failing_sets_needs_review() -> None:
    bad_order = _make_order(grand_total=220.0)
    is_valid, delta = validate_order(bad_order)
    assert is_valid is False
    assert delta == -5.0
    assert bad_order.needs_review is True


def test_get_orders_and_needs_review_filter() -> None:
    ok_order = _make_order(order_id="ORD-OK", file_hash="h1", grand_total=215.0)
    review_order = _make_order(order_id="ORD-REV", file_hash="h2", grand_total=250.0)
    validate_order(ok_order)
    validate_order(review_order)

    db.insert_order(ok_order)
    db.insert_order(review_order)

    with TestClient(main.app) as client:
        all_resp = client.get("/orders")
        assert all_resp.status_code == 200
        assert len(all_resp.json()) == 2

        rev_resp = client.get("/orders?needs_review=true")
        assert rev_resp.status_code == 200
        rev_data = rev_resp.json()
        assert len(rev_data) == 1
        assert rev_data[0]["order_id"] == "ORD-REV"
        assert rev_data[0]["needs_review"] is True


def test_base_parser_is_abstract() -> None:
    with pytest.raises(TypeError):
        BaseParser()  # type: ignore[abstract]


def test_insert_order_rolls_back_on_line_item_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad_order = _make_order(order_id="ORD-ROLLBACK", file_hash="rollback-hash")
    bad_order.line_items[1].raw_name = None  # type: ignore[assignment]

    with pytest.raises(Exception):
        db.insert_order(bad_order)

    assert db.file_hash_exists("rollback-hash") is False
    assert db.get_orders() == []


def test_concurrent_file_db_writes_and_pagination(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    db_file = tmp_path / "concurrent.duckdb"
    monkeypatch.setenv("DB_PATH", str(db_file))
    db.init_db()

    def write_one(idx: int) -> None:
        order = _make_order(
            order_id=f"ORD-CONC-{idx}",
            file_hash=f"conc-hash-{idx}",
            grand_total=215.0,
        )
        db.insert_order(order)

    with ThreadPoolExecutor(max_workers=4) as pool:
        list(pool.map(write_one, range(8)))

    all_orders = db.get_orders()
    assert len(all_orders) == 8

    with TestClient(main.app) as client:
        page1 = client.get("/orders?limit=3&offset=0").json()
        page2 = client.get("/orders?limit=3&offset=3").json()
    assert len(page1) == 3
    assert len(page2) == 3
    assert {o["order_id"] for o in page1}.isdisjoint(
        {o["order_id"] for o in page2}
    )


def test_clear_all_orders_respects_foreign_keys(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("DB_PATH", str(tmp_path / "clear_test.duckdb"))
    db.init_db()
    db.insert_order(_make_order(order_id="ORD-CLR-1", file_hash="clr-hash-1"))
    assert len(db.get_orders()) == 1

    db.clear_all_orders()
    assert db.get_orders() == []

def test_reset_rolls_back_on_schema_failure(monkeypatch, tmp_path):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "rollback.duckdb"))
    db.init_db()
    original = _make_order()
    db.insert_order(original)

    def fail_recreate(conn):
        raise RuntimeError("injected schema error")

    with monkeypatch.context() as patch:
        patch.setattr(db, "init_db", fail_recreate)
        with pytest.raises(RuntimeError, match="injected schema error"):
            db.clear_all_orders(expected_count=1)

    restored, = db.get_orders()
    assert restored.order_id == original.order_id
    assert restored.line_items == original.line_items
    assert db.clear_all_orders(expected_count=1) == 1
    assert db.clear_all_orders(expected_count=0) == 0
    db.insert_order(original)
    assert db.get_orders()[0].line_items == original.line_items
    with db.get_connection() as conn, pytest.raises(duckdb.ConstraintException):
        conn.execute("INSERT INTO line_items VALUES ('x', 'missing', 'Tea', 'tea', 1, 2, 2)")


def test_ledger_reset_checks_count_and_clears_imports_and_samples() -> None:
    db.insert_order(_make_order(order_id="IMPORT", file_hash="upload-hash"))
    with TestClient(main.app) as client:
        assert client.post("/demo/seed").status_code == 200
        assert client.delete("/orders").status_code == 422
        assert client.delete("/orders?expected_count=8").status_code == 409
        assert client.get("/stats/overview").json()["total_orders"] == 9
        assert client.delete("/orders?expected_count=9").json() == {"deleted": 9}
        stats = client.get("/stats/overview").json()
        assert stats["total_orders"] == stats["total_spend"] == stats["needs_review_count"] == 0
        with db.get_connection() as conn:
            assert conn.execute("SELECT COUNT(*) FROM line_items").fetchone()[0] == 0
        assert not db.file_hash_exists("upload-hash")
        db.insert_order(_make_order(order_id="IMPORT", file_hash="upload-hash"))
        assert len(client.get("/orders").json()) == 1


def test_demo_reset_never_deletes_real_uploads() -> None:
    db.insert_order(_make_order(order_id="REAL", file_hash="real-hash"))
    with TestClient(main.app) as client:
        assert client.post("/demo/seed").status_code == 200
        assert client.get("/stats/overview").json()["demo_count"] == 8
        assert client.delete("/demo/reset").status_code == 200
        assert [o["order_id"] for o in client.get("/orders").json()] == ["REAL"]
        assert client.get("/stats/overview").json()["demo_count"] == 0
        assert client.delete("/orders/REAL").status_code == 200
        assert client.get("/orders").json() == []


def test_review_rejects_invalid_totals_and_accepts_corrected_items() -> None:
    order = _make_order(order_id="REVIEW", file_hash="review-hash", grand_total=250.0)
    validate_order(order)
    db.insert_order(order)
    with TestClient(main.app) as client:
        bad = client.patch("/orders/REVIEW/review", json={"needs_review": False})
        assert bad.status_code == 422
        assert client.patch("/orders/REVIEW/review", json={"grand_total": -1}).status_code == 422
        assert client.get("/orders?needs_review=true").json()[0]["grand_total"] == 250
        good = client.patch("/orders/REVIEW/review", json={
            "needs_review": False, "subtotal": 235, "grand_total": 250,
            "line_items": [{"raw_name": "Milk 1 L", "quantity": 2, "total_price": 235}],
            "order_date": "2026-12-01T00:00:00Z",
        })
        assert good.status_code == 200, good.text
        result = client.get("/orders").json()[0]
        assert result["needs_review"] is False
        assert result["line_items"][0]["canonical_name"] == "milk"
        assert result["line_items"][0]["unit_price"] == 117.5


def test_search_and_pagination_across_all_receipts() -> None:
    for i in range(5):
        order = _make_order(order_id=f"ORD-{i}", file_hash=f"hash-{i}")
        db.insert_order(order)
    with TestClient(main.app) as client:
        assert len(client.get("/orders?search=milk&limit=2&offset=2").json()) == 2
        assert client.get("/orders?platform=zepto").json() == []
        assert client.get("/orders?search=ORD-0").json()[0]["order_id"] == "ORD-0"
        assert client.get("/stats/platforms").json()[0]["count"] == 5


def test_local_api_rejects_untrusted_origins_and_hosts() -> None:
    with TestClient(main.app) as client:
        assert client.post("/demo/seed", headers={"Origin": "https://evil.example"}).status_code == 403
        assert client.get("/orders", headers={"Host": "evil.example"}).status_code == 400
        assert client.get("/orders").json() == []
        assert client.post("/demo/seed", headers={"Origin": "http://localhost:3000"}).status_code == 200


def test_malformed_pdf_returns_actionable_error() -> None:
    with TestClient(main.app) as client:
        response = client.post("/upload", files={"file": ("broken.pdf", b"%PDF-1.4 broken", "application/pdf")})
        assert response.status_code == 422
        assert "PDF" in response.json()["detail"]

def test_cross_platform_receipt_numbers_and_migration(tmp_path, monkeypatch):
    db_file = tmp_path / "legacy.duckdb"
    monkeypatch.setenv("DB_PATH", str(db_file))
    with duckdb.connect(str(db_file)) as conn:
        conn.execute("""CREATE TABLE orders (
          order_id VARCHAR PRIMARY KEY, platform VARCHAR, order_date TIMESTAMP, subtotal DOUBLE,
          handling_fee DOUBLE, delivery_fee DOUBLE, surge_fee DOUBLE, tax DOUBLE, discount DOUBLE,
          grand_total DOUBLE, needs_review BOOLEAN, file_hash VARCHAR UNIQUE
        )""")
        conn.execute("""CREATE TABLE line_items (id VARCHAR PRIMARY KEY, order_id VARCHAR REFERENCES orders(order_id),
          raw_name VARCHAR, canonical_name VARCHAR, quantity DOUBLE, unit_price DOUBLE, total_price DOUBLE)""")
        conn.execute("INSERT INTO orders VALUES ('LEGACY','blinkit','2025-12-01',10,0,0,0,0,0,10,false,'legacy-hash')")
        conn.execute("INSERT INTO line_items VALUES ('old-item','LEGACY','Milk','milk',1,10,10)")
    db.init_db()
    assert db.get_orders()[0].receipt_number == "LEGACY"
    assert db.get_orders()[0].line_items[0].raw_name == "Milk"
    other = _make_order("zepto:LEGACY", "new-hash")
    other.platform = "zepto"
    other.receipt_number = "LEGACY"
    db.insert_order(other)
    duplicate = _make_order("blinkit:LEGACY", "different-hash")
    duplicate.receipt_number = "LEGACY"
    with pytest.raises(duckdb.ConstraintException):
        db.insert_order(duplicate)
    assert len(db.get_orders()) == 2


def test_ocr_upload_end_to_end(tmp_path):
    from PIL import Image, ImageDraw
    path = tmp_path / "scanned.pdf"
    img = Image.new("RGB", (1200, 700), "white")
    draw = ImageDraw.Draw(img)
    lines = ["Blinkit Tax Invoice", "Order Id: BLK-SCAN-101", "Invoice Date: 10-Sep-2025",
             "1. Tata Salt 1 kg x 2  56.00", "Handling Charge: 4.00", "Grand Total: 60.00"]
    for i, line in enumerate(lines):
        draw.text((40, 40 + i*70), line, fill="black", font_size=30)
    img.save(path, "PDF")
    with TestClient(main.app) as client:
        r = client.post("/upload", files={"file": ("scanned.pdf", path.read_bytes(), "application/pdf")})
        assert r.status_code == 200, r.text
        order = r.json()["order"]
        assert order["extraction_method"] == "ocr"
        assert order["receipt_number"] == "BLK-SCAN-101"
        assert order["order_id"].startswith("blinkit:")
        assert order["grand_total"] == 60
        assert len(order["line_items"]) == 1
        assert client.get("/orders").json()[0]["extraction_method"] == "ocr"
        assert client.post("/upload", files={"file": ("same.pdf", path.read_bytes(), "application/pdf")}).status_code == 409


def test_digital_to_ocr_recovery_and_manual_selection(monkeypatch):
    from parsers.common import InvoiceDocument, OCRDiagnostics
    def extract(path, force_ocr=False):
        if force_ocr:
            return InvoiceDocument("Zepto\nOrder Id: ZEP-FALLBACK\nDate: 10-Sep-2025\nTata Salt x 1 28.00\nGrand Total: 28.00", [], "ocr", OCRDiagnostics())
        return InvoiceDocument("Zepto\nOrder Id: ZEP-FALLBACK\nDate: 10-Sep-2025\nGrand Total: 28.00", [], "pdf", OCRDiagnostics())
    monkeypatch.setattr(main, "extract_invoice_document", extract)
    with TestClient(main.app) as client:
        r = client.post("/upload", files={"file": ("hybrid.pdf", b"%PDF-1.4 hybrid", "application/pdf")})
        assert r.status_code == 200, r.text
        assert r.json()["order"]["extraction_method"] == "ocr"
        assert not r.json()["order"]["needs_review"]
        monthly = client.get("/stats/spend").json()
        assert monthly[0]["spend"] == 28

    monkeypatch.setattr(main, "extract_invoice_document", lambda path, force_ocr=False:
        InvoiceDocument("Receipt\nOrder Id: MANUAL-1\nDate: 10-Sep-2025\nTata Salt x 1 28.00\nGrand Total: 28.00", [], "ocr", OCRDiagnostics()))
    with TestClient(main.app) as client:
        r = client.post("/upload", files={"file": ("other.pdf", b"%PDF-1.4 other", "application/pdf")})
        assert r.status_code == 422
        r = client.post("/upload?platform=swiggy", files={"file": ("other.pdf", b"%PDF-1.4 other", "application/pdf")})
        assert r.status_code == 200
        assert r.json()["order"]["needs_review"]
        assert any("manually" in x for x in r.json()["order"]["review_reasons"])


def test_low_confidence_numeric_diagnostics_flags_order(monkeypatch):
    from parsers.common import InvoiceDocument, OCRDiagnostics
    diagnostics = OCRDiagnostics(scores=[0.9]*20 + [0.4], low_confidence_numeric=1)
    monkeypatch.setattr(main, "extract_invoice_document", lambda path, force_ocr=False:
        InvoiceDocument("Blinkit\nOrder Id: BLK-UNCERTAIN\nDate: 10-Sep-2025\nTata Salt x 1 28.00\nGrand Total: 28.00", [], "ocr", diagnostics))
    with TestClient(main.app) as client:
        result = client.post("/upload", files={"file": ("ocr.pdf", b"%PDF-1.4 scan", "application/pdf")})
        assert result.status_code == 200
        order = result.json()["order"]
        assert order["needs_review"]
        assert "low-confidence" in order["review_reasons"][0]
        assert client.get("/stats/overview").json()["total_spend"] == 0


def _image_receipt(platform="Blinkit", receipt="IMG-101", long=False):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (1100, 3250 if long else 700), "white")
    draw = ImageDraw.Draw(img)
    lines = [f"{platform} Order Summary", f"Order Id: {receipt}", "Order Date: 10-Sep-2025",
             "1. Tata Salt 1 kg x 2  56.00", "Handling Charge: 4.00", "Grand Total: 60.00"]
    positions = [50, 115, 180, 1500, 2000, 3050] if long else [40 + i*70 for i in range(6)]
    for y, line in zip(positions, lines):
        draw.text((40, y), line, fill="black", font_size=34)
    return img


@pytest.mark.parametrize("fmt,ext,platform,expected", [
    ("PNG", "png", "Blinkit", "blinkit"),
    ("JPEG", "jpg", "Zepto", "zepto"),
    ("WEBP", "webp", "Swiggy Instamart", "swiggy"),
])
def test_image_receipt_upload_formats(fmt, ext, platform, expected):
    from io import BytesIO
    buf = BytesIO()
    _image_receipt(platform).save(buf, fmt)
    content = buf.getvalue()
    with TestClient(main.app) as client:
        payload = {"file": (f"receipt.{ext}", content, "application/octet-stream")}
        response = client.post("/upload", files=payload)
        assert response.status_code == 200, response.text
        order = response.json()["order"]
        assert order["platform"] == expected
        assert order["receipt_number"] == "IMG-101"
        assert order["extraction_method"] == "ocr"
        assert order["grand_total"] == 60
        assert len(order["line_items"]) == 1
        assert not order["needs_review"], order["review_reasons"]
        assert client.post("/upload", files=payload).status_code == 409


def test_long_receipt_screenshot_preserves_rows():
    from io import BytesIO
    buf = BytesIO()
    _image_receipt(receipt="IMG-LONG-101", long=True).save(buf, "PNG")
    with TestClient(main.app) as client:
        response = client.post("/upload", files={"file": ("long.png", buf.getvalue(), "image/png")})
        assert response.status_code == 200, response.text
        order = response.json()["order"]
        assert order["receipt_number"] == "IMG-LONG-101"
        assert order["grand_total"] == 60
        assert len(order["line_items"]) == 1
        assert not order["needs_review"], order["review_reasons"]


def test_image_input_validation(monkeypatch):
    from io import BytesIO
    from parsers import common
    from PIL import Image
    buf = BytesIO()
    Image.new("RGB", (200, 200), "white").save(buf, "PNG")
    content = buf.getvalue()
    with TestClient(main.app) as client:
        for name, data, status in [("fake.png", b"not an image", 400), ("corrupt.png", b"\x89PNG\r\n\x1a\ncorrupt", 422)]:
            assert client.post("/upload", files={"file": (name, data, "image/png")}).status_code == status
        monkeypatch.setattr(common, "MAX_IMAGE_PIXELS", 100)
        large = client.post("/upload", files={"file": ("too-big.png", content, "image/png")})
        assert large.status_code == 413
        monkeypatch.setattr(common, "MAX_IMAGE_PIXELS", 40_000_000)
        monkeypatch.setattr(common, "_recognize_image", lambda *a, **kw: [])
        blank = client.post("/upload?platform=blinkit", files={"file": ("blank.png", content, "image/png")})
        assert blank.status_code == 422
        assert "No readable" in blank.json()["detail"]
        assert client.get("/orders").json() == []


def test_image_transparency_and_exif_orientation(monkeypatch):
    from io import BytesIO
    from PIL import Image
    from parsers import common
    observed = []
    def inspect(image, **kwargs):
        observed.append((image.size, image.getpixel((0, 0))))
        return []
    monkeypatch.setattr(common, "_recognize_image", inspect)
    transparent = BytesIO()
    Image.new("RGBA", (80, 120), (0, 0, 0, 0)).save(transparent, "PNG")
    common.extract_image_document(transparent.getvalue())
    assert observed[-1] == ((80, 120), (255, 255, 255))
    rotated = BytesIO()
    photo = Image.new("RGB", (100, 60), "white")
    exif = photo.getexif()
    exif[274] = 6  # Phone orientation tag: rotate 90 degrees clockwise.
    photo.save(rotated, "JPEG", exif=exif)
    common.extract_image_document(rotated.getvalue())
    assert observed[-1][0] == (60, 100)


def test_cross_format_duplicate_receipt_and_animated_image(monkeypatch):
    from io import BytesIO
    from PIL import Image
    from parsers.common import InvoiceDocument, OCRDiagnostics
    text = "Blinkit\nOrder Id: IMAGE-DUP-123\nDate: 10-Sep-2025\nTata Salt x 1 28.00\nGrand Total: 28.00"
    monkeypatch.setattr(main, "extract_image_document", lambda content: InvoiceDocument(text, [], "ocr", OCRDiagnostics()))
    monkeypatch.setattr(main, "extract_invoice_document", lambda path, force_ocr=False: InvoiceDocument(text, [], "pdf", OCRDiagnostics()))
    img = BytesIO()
    Image.new("RGB", (100, 100), "white").save(img, "PNG")
    with TestClient(main.app) as client:
        assert client.post("/upload", files={"file": ("receipt.pdf", b"%PDF-1.4 fixture", "application/pdf")}).status_code == 200
        assert client.post("/upload", files={"file": ("receipt.png", img.getvalue(), "image/png")}).status_code == 409
        assert len(client.get("/orders").json()) == 1

    from parsers.common import extract_image_document
    animation = BytesIO()
    Image.new("RGB", (20, 20), "white").save(animation, "PNG", save_all=True,
        append_images=[Image.new("RGB", (20, 20), "black")], duration=100)
    with pytest.raises(ValueError, match="Animated"):
        extract_image_document(animation.getvalue())


def test_food_order_screenshot_ocr_end_to_end():
    """A small-font, two-column app receipt with a struck-through delivery fee."""
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont
    image = Image.new("RGB", (720, 1600), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=22)
    header = ImageFont.load_default(size=25)
    draw.text((45, 100), "ORDER #FOOD-DEMO-321", font=header, fill="black")
    draw.text((45, 140), "Delivered, 1 Item, Rs 71", font=font, fill="#686868")
    draw.text((45, 475), "Order delivered on October 23, 9:54 PM", font=font, fill="#686868")
    draw.rectangle((0, 690, 720, 790), fill="#f0f0f0")
    draw.text((25, 728), "BILL DETAILS", font=header, fill="#424242")
    rows = [
        ("Blue Berry Cheesecake Slice x 1", "Rs 199"),
        ("Item Total", "Rs 199"),
        ("Restaurant Packaging", "Rs 10"),
        ("Platform fee with GST", "Rs 17.98"),
        ("Discount Applied (OFFER)", "-Rs 159.20"),
        ("Delivery Fee (FREE with Swiggy One) | 1.6 kms", "45 FREE"),
        ("Taxes", "Rs 3.49"),
        ("Paid Via Cash          Bill Total", "Rs 71"),
    ]
    for i, (label, value) in enumerate(rows):
        y = 830 + i * 48
        draw.text((26, y), label, font=font, fill="#686868")
        draw.text((694, y), value, font=font, fill="#252525", anchor="ra")
    draw.text((26, 1280), "ALL CONVERSATION THREADS", font=header, fill="#424242")
    draw.text((26, 1360), "Payment and billing related query", font=font, fill="#686868")
    buf = BytesIO()
    image.save(buf, "PNG")
    with TestClient(main.app) as client:
        response = client.post("/upload", files={"file": ("food-history.png", buf.getvalue(), "image/png")})
        assert response.status_code == 200, response.text
        order = response.json()["order"]
        assert order["platform"] == "swiggy"
        assert order["receipt_number"] == "FOOD-DEMO-321"
        assert len(order["line_items"]) == 1, order
        assert order["subtotal"] == 199
        assert order["handling_fee"] == 27.98
        assert order["delivery_fee"] == 0
        assert order["tax"] == 3.49
        assert order["discount"] == 159.2
        assert order["grand_total"] == 71
        assert response.json()["is_valid"] is True
        assert order["needs_review"] is True
        assert "Receipt year missing" in order["review_reasons"]
        assert client.get("/orders").json()[0]["receipt_month_day"] == "10-23"
        url = "/orders/" + order["order_id"] + "/review"
        assert client.patch(url, json={"needs_review": False}).status_code == 422
        approved = client.patch(url, json={"needs_review": False, "order_date": "2025-10-23T00:00:00Z"})
        assert approved.status_code == 200, approved.text
        saved = client.get("/orders").json()[0]
        assert saved["receipt_month_day"] is None
        assert saved["order_date"].startswith("2025-10-23")

def test_suggestions_gracefully_handle_missing_and_corrupt_models(monkeypatch, tmp_path):
    from parsers import hybrid
    from parsers.common import InvoiceDocument, OCRDiagnostics

    monkeypatch.setattr(hybrid, "DATA", tmp_path)
    doc = InvoiceDocument("Tea", [], "ocr", OCRDiagnostics(boxes=[[0, 0, 10, 10, "Tea"]]))
    order = _make_order().model_copy(update={"line_items": [], "needs_review": True})
    hybrid.suggest_items(order, doc, b"")
    assert order.needs_review and not order.item_suggestions
    folder = tmp_path / "rounds"
    folder.mkdir()
    for name in ("best.npz", "vocabulary.json", "config.json"):
        (folder / name).write_bytes(b"broken")
    hybrid.suggest_items(order, doc, b"")
    assert order.needs_review and not order.item_suggestions


def test_image_suggestions_stay_out_of_items_until_review(monkeypatch, tmp_path):
    from parsers import hybrid
    from parsers.common import InvoiceDocument, OCRDiagnostics
    folder = tmp_path / 'data' / 'rounds'
    folder.mkdir(parents=True)
    for filename in ('best.npz', 'config.json', 'vocabulary.json'):
        (folder / filename).touch()
    monkeypatch.setattr(hybrid, 'DATA', tmp_path / 'data')
    text = "Swiggy\nOrder ID: TEST-9123\nOrder Date: 15-Nov-2025\nSubtotal 80\nGrand Total 80"
    doc = InvoiceDocument(text, [], 'ocr', OCRDiagnostics(boxes=[[0,0,50,10,'Lemon Tea']]))
    monkeypatch.setattr(main, 'extract_image_document', lambda _: doc)
    proposed = {'raw_name': 'Lemon Tea', 'quantity': 2, 'total_price': 80}
    monkeypatch.setattr(hybrid, 'infer', lambda *args: [proposed])
    with TestClient(main.app) as client:
        response = client.post('/upload', files={'file': ('test.png', b'\x89PNG\r\n\x1a\ntest', 'image/png')})
        assert response.status_code == 200, response.text
        order = client.get('/orders?needs_review=true').json()[0]
        assert order['item_suggestions'] == [proposed]
        assert order['line_items'] == []
        url = '/orders/' + order['order_id'] + '/review'
        assert client.patch(url, json={'needs_review': False}).status_code == 422
        approved = client.patch(url, json={'needs_review': False, 'receipt_number': 'TEST-9123',
            'order_date': '2025-11-15T00:00:00Z', 'line_items': [proposed]})
        assert approved.status_code == 200, approved.text
        saved = client.get('/orders').json()[0]
        assert saved['item_suggestions'] == []
        assert saved['line_items'][0]['quantity'] == 2


def test_complete_receipt_skips_model():
    from parsers.hybrid import needs_items
    assert not needs_items(_make_order())


def test_joined_units_and_indian_grouping():
    from parsers.common import parse_invoice_text
    items, *_, subtotal, total = parse_invoice_text(
        'FreshSpices200gx2 1,20,000.00\nSubtotal 1,20,000.00\nGrand Total Rs. 1,20,000.00')
    assert subtotal == total == 120000
    assert [(i.raw_name, i.quantity, i.total_price) for i in items] == [('Fresh Spices200g', 2, 120000)]
    assert not parse_invoice_text('ReferenceABCx3 100.00')[0]
