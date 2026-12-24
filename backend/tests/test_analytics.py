from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import db  # noqa: E402
import main  # noqa: E402
from models import LineItem, ParsedOrder  # noqa: E402
from parsers import PARSERS, SwiggyParser, ZeptoParser  # noqa: E402
from parsers.normalizer import normalize_item_name  # noqa: E402
from validator import validate_order  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_memory_db(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DB_PATH", ":memory:")
    db.reset_memory_connection()
    db.init_db()
    yield
    db.reset_memory_connection()


def _seed_multi_month_orders() -> None:
    orders = [
        ParsedOrder(
            order_id="ORD-B1",
            platform="blinkit",
            order_date=datetime(2025, 10, 5, 10, 0, tzinfo=timezone.utc),
            subtotal=82.0,
            handling_fee=4.0,
            delivery_fee=15.0,
            surge_fee=0.0,
            tax=0.0,
            discount=10.0,
            grand_total=91.0,
            needs_review=False,
            file_hash="hash-b1",
            line_items=[
                LineItem(
                    raw_name="Amul Taaza Toned Milk 500 ml",
                    canonical_name=normalize_item_name("Amul Taaza Toned Milk 500 ml"),
                    quantity=2.0,
                    unit_price=27.0,
                    total_price=54.0,
                ),
                LineItem(
                    raw_name="Tata Salt 1 kg",
                    canonical_name=normalize_item_name("Tata Salt 1 kg"),
                    quantity=1.0,
                    unit_price=28.0,
                    total_price=28.0,
                ),
            ],
        ),
        ParsedOrder(
            order_id="ORD-Z1",
            platform="zepto",
            order_date=datetime(2025, 10, 18, 12, 0, tzinfo=timezone.utc),
            subtotal=71.0,
            handling_fee=5.0,
            delivery_fee=20.0,
            surge_fee=10.0,
            tax=0.0,
            discount=5.0,
            grand_total=101.0,
            needs_review=False,
            file_hash="hash-z1",
            line_items=[
                LineItem(
                    raw_name="Amul Taaza Toned Milk 500ml",
                    canonical_name=normalize_item_name("Amul Taaza Toned Milk 500ml"),
                    quantity=1.0,
                    unit_price=26.0,
                    total_price=26.0,
                ),
                LineItem(
                    raw_name="Brown Bread 400 g",
                    canonical_name=normalize_item_name("Brown Bread 400 g"),
                    quantity=1.0,
                    unit_price=45.0,
                    total_price=45.0,
                ),
            ],
        ),
        ParsedOrder(
            order_id="ORD-S1",
            platform="swiggy",
            order_date=datetime(2025, 11, 2, 18, 0, tzinfo=timezone.utc),
            subtotal=88.0,
            handling_fee=6.0,
            delivery_fee=25.0,
            surge_fee=15.0,
            tax=0.0,
            discount=20.0,
            grand_total=114.0,
            needs_review=False,
            file_hash="hash-s1",
            line_items=[
                LineItem(
                    raw_name="Amul Taaza Toned Milk (500 ml)",
                    canonical_name=normalize_item_name("Amul Taaza Toned Milk (500 ml)"),
                    quantity=2.0,
                    unit_price=29.0,
                    total_price=58.0,
                ),
                LineItem(
                    raw_name="Tata Salt (1 kg)",
                    canonical_name=normalize_item_name("Tata Salt (1 kg)"),
                    quantity=1.0,
                    unit_price=30.0,
                    total_price=30.0,
                ),
            ],
        ),
        ParsedOrder(
            order_id="ORD-B2",
            platform="blinkit",
            order_date=datetime(2025, 11, 15, 9, 0, tzinfo=timezone.utc),
            subtotal=30.0,
            handling_fee=4.0,
            delivery_fee=0.0,
            surge_fee=0.0,
            tax=0.0,
            discount=0.0,
            grand_total=34.0,
            needs_review=False,
            file_hash="hash-b2",
            line_items=[
                LineItem(
                    raw_name="Amul Taaza Toned Milk 500 ml",
                    canonical_name=normalize_item_name("Amul Taaza Toned Milk 500 ml"),
                    quantity=1.0,
                    unit_price=30.0,
                    total_price=30.0,
                ),
            ],
        ),
        ParsedOrder(
            order_id="ORD-Z2",
            platform="zepto",
            order_date=datetime(2025, 11, 22, 20, 0, tzinfo=timezone.utc),
            subtotal=32.0,
            handling_fee=5.0,
            delivery_fee=15.0,
            surge_fee=5.0,
            tax=0.0,
            discount=0.0,
            grand_total=57.0,
            needs_review=False,
            file_hash="hash-z2",
            line_items=[
                LineItem(
                    raw_name="Tata Salt 1 kg",
                    canonical_name=normalize_item_name("Tata Salt 1 kg"),
                    quantity=1.0,
                    unit_price=32.0,
                    total_price=32.0,
                ),
            ],
        ),
        ParsedOrder(
            order_id="ORD-S2",
            platform="swiggy",
            order_date=datetime(2025, 12, 1, 14, 0, tzinfo=timezone.utc),
            subtotal=80.0,
            handling_fee=5.0,
            delivery_fee=10.0,
            surge_fee=0.0,
            tax=0.0,
            discount=0.0,
            grand_total=95.0,
            needs_review=True,
            file_hash="hash-s2",
            line_items=[
                LineItem(
                    raw_name="Farm Fresh Eggs (Pack of 6)",
                    canonical_name=normalize_item_name("Farm Fresh Eggs (Pack of 6)"),
                    quantity=1.0,
                    unit_price=80.0,
                    total_price=80.0,
                ),
            ],
        ),
    ]
    for order in orders:
        db.insert_order(order)


def test_zepto_and_swiggy_parsers_registered_and_parse() -> None:
    assert any(isinstance(p, ZeptoParser) for p in PARSERS)
    assert any(isinstance(p, SwiggyParser) for p in PARSERS)

    zepto = ZeptoParser()
    zepto_text = """
    Zepto Instant Delivery
    Kiranakart Technologies Private Limited
    Order Id: ZEP-1001
    Order Date: 18-Oct-2025
    1. Amul Taaza Toned Milk 500 ml x 1  26.00
    Handling Fee: 5.00
    Delivery Fee: 20.00
    Small Cart Fee: 10.00
    Coupon Discount: 5.00
    Grand Total: 56.00
    """
    assert zepto.can_parse(zepto_text) is True
    z_order = zepto.parse("", zepto_text)
    assert z_order.platform == "zepto"
    assert z_order.order_id == "ZEP-1001"
    assert z_order.line_items[0].canonical_name == "amul taaza toned milk"
    assert z_order.surge_fee == 10.0
    z_valid, z_delta = validate_order(z_order)
    assert z_valid is True
    assert z_delta == 0.0

    swiggy = SwiggyParser()
    swiggy_text = """
    Swiggy Instamart
    Bundl Technologies Private Limited
    Order Id: SWG-2002
    Order Date: 02-Nov-2025
    1. Amul Taaza Toned Milk 500 ml x 2  58.00
    Platform Fee: 6.00
    Delivery Partner Fee: 25.00
    Rain Surge Fee: 15.00
    Discount: 20.00
    Grand Total: 84.00
    """
    assert swiggy.can_parse(swiggy_text) is True
    s_order = swiggy.parse("", swiggy_text)
    assert s_order.platform == "swiggy"
    assert s_order.order_id == "SWG-2002"
    assert s_order.line_items[0].canonical_name == "amul taaza toned milk"
    assert s_order.handling_fee == 6.0
    assert s_order.delivery_fee == 25.0
    assert s_order.surge_fee == 15.0
    s_valid, s_delta = validate_order(s_order)
    assert s_valid is True
    assert s_delta == 0.0


def test_stats_overview_math() -> None:
    _seed_multi_month_orders()
    with TestClient(main.app) as client:
        resp = client.get("/stats/overview")

    assert resp.status_code == 200
    data = resp.json()
    assert data["total_orders"] == 6
    assert data["total_spend"] == 397.0
    assert data["total_hidden_fees"] == 129.0
    assert data["hidden_fee_pct"] == 32.49
    assert data["needs_review_count"] == 1


def test_stats_fees_monthly_breakdown() -> None:
    _seed_multi_month_orders()
    with TestClient(main.app) as client:
        resp = client.get("/stats/fees")

    assert resp.status_code == 200
    rows = resp.json()
    assert len(rows) == 5
    assert rows == [
        {
            "month": "2025-10",
            "platform": "blinkit",
            "handling_fee": 4.0,
            "delivery_fee": 15.0,
            "surge_fee": 0.0,
            "discount": 10.0,
        },
        {
            "month": "2025-10",
            "platform": "zepto",
            "handling_fee": 5.0,
            "delivery_fee": 20.0,
            "surge_fee": 10.0,
            "discount": 5.0,
        },
        {
            "month": "2025-11",
            "platform": "blinkit",
            "handling_fee": 4.0,
            "delivery_fee": 0.0,
            "surge_fee": 0.0,
            "discount": 0.0,
        },
        {
            "month": "2025-11",
            "platform": "swiggy",
            "handling_fee": 6.0,
            "delivery_fee": 25.0,
            "surge_fee": 15.0,
            "discount": 20.0,
        },
        {
            "month": "2025-11",
            "platform": "zepto",
            "handling_fee": 5.0,
            "delivery_fee": 15.0,
            "surge_fee": 5.0,
            "discount": 0.0,
        },
    ]


def test_stats_inflation_repeat_items() -> None:
    _seed_multi_month_orders()
    with TestClient(main.app) as client:
        resp = client.get("/stats/inflation")

    assert resp.status_code == 200
    items = {item["canonical_name"]: item for item in resp.json()}
    assert set(items.keys()) == {"amul taaza toned milk", "tata salt"}

    milk = items["amul taaza toned milk"]
    assert milk["purchase_count"] == 4
    assert milk["first_unit_price"] == 54.0
    assert milk["latest_unit_price"] == 60.0
    assert milk["pct_change"] == 11.11
    assert milk["cheapest_platform"] == "zepto"
    assert [h["platform"] for h in milk["history"]] == [
        "blinkit",
        "zepto",
        "swiggy",
        "blinkit",
    ]

    salt = items["tata salt"]
    assert salt["purchase_count"] == 3
    assert salt["first_unit_price"] == 28.0
    assert salt["latest_unit_price"] == 32.0
    assert salt["pct_change"] == 14.29
    assert salt["cheapest_platform"] == "blinkit"
    assert len(salt["history"]) == 3


def test_patch_order_review_updates_fees_and_clears_flag() -> None:
    _seed_multi_month_orders()
    with TestClient(main.app) as client:
        patch_resp = client.patch(
            "/orders/ORD-S2/review",
            json={
                "needs_review": False,
                "handling_fee": 10.0,
                "grand_total": 100.0,
            },
        )
        assert patch_resp.status_code == 200
        assert patch_resp.json() == {"order_id": "ORD-S2", "needs_review": False}

        overview = client.get("/stats/overview").json()
        assert overview["needs_review_count"] == 0
        assert overview["total_hidden_fees"] == 149.0
        assert overview["total_spend"] == 497.0


def test_inflation_normalizes_pack_sizes_and_requires_distinct_orders() -> None:
    # Two rows in the same order for "oats" should NOT count as 2 purchases
    same_order = ParsedOrder(
        order_id="ORD-SAME",
        platform="blinkit",
        order_date=datetime(2025, 10, 1, 10, 0, tzinfo=timezone.utc),
        subtotal=100.0,
        grand_total=100.0,
        file_hash="hash-same",
        line_items=[
            LineItem(
                raw_name="Rolled Oats 500 g",
                canonical_name=normalize_item_name("Rolled Oats 500 g"),
                quantity=1.0,
                unit_price=50.0,
                total_price=50.0,
            ),
            LineItem(
                raw_name="Rolled Oats 500 g",
                canonical_name=normalize_item_name("Rolled Oats 500 g"),
                quantity=1.0,
                unit_price=50.0,
                total_price=50.0,
            ),
        ],
    )
    # Milk bought as 500 ml (₹27 => ₹54/L) then 1 L (₹54 => ₹54/L) => 0% real drift
    milk_small = ParsedOrder(
        order_id="ORD-M1",
        platform="blinkit",
        order_date=datetime(2025, 10, 5, 10, 0, tzinfo=timezone.utc),
        subtotal=27.0,
        grand_total=27.0,
        file_hash="hash-m1",
        line_items=[
            LineItem(
                raw_name="Amul Taaza Toned Milk 500 ml",
                canonical_name=normalize_item_name("Amul Taaza Toned Milk 500 ml"),
                quantity=1.0,
                unit_price=27.0,
                total_price=27.0,
            )
        ],
    )
    milk_large = ParsedOrder(
        order_id="ORD-M2",
        platform="zepto",
        order_date=datetime(2025, 11, 5, 10, 0, tzinfo=timezone.utc),
        subtotal=54.0,
        grand_total=54.0,
        file_hash="hash-m2",
        line_items=[
            LineItem(
                raw_name="Amul Taaza Toned Milk 1 L",
                canonical_name=normalize_item_name("Amul Taaza Toned Milk 1 L"),
                quantity=1.0,
                unit_price=54.0,
                total_price=54.0,
            )
        ],
    )
    for o in (same_order, milk_small, milk_large):
        db.insert_order(o)

    with TestClient(main.app) as client:
        data = client.get("/stats/inflation").json()

    items = {i["canonical_name"]: i for i in data}
    assert "rolled oats" not in items
    assert items["amul taaza toned milk"]["comparable_unit"] == "L"
    assert items["amul taaza toned milk"]["pct_change"] == 0.0
    assert items["amul taaza toned milk"]["first_unit_price"] == 54.0
    assert items["amul taaza toned milk"]["latest_unit_price"] == 54.0
    assert [h["unit_price"] for h in items["amul taaza toned milk"]["history"]] == [54.0, 54.0]
