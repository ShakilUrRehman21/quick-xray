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
