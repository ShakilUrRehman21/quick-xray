from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path
import os
import json
import threading
from typing import Iterator
import uuid

import duckdb

from models import LineItem, ParsedOrder

_MEMORY_CONN: duckdb.DuckDBPyConnection | None = None
_DB_LOCK = threading.RLock()


def get_db_path() -> str:
    return os.getenv("DB_PATH", str(Path(__file__).resolve().parent / "data.duckdb"))


def reset_memory_connection() -> None:
    global _MEMORY_CONN
    with _DB_LOCK:
        if _MEMORY_CONN is not None:
            _MEMORY_CONN.close()
            _MEMORY_CONN = None


@contextmanager
def get_connection(
    conn: duckdb.DuckDBPyConnection | None = None,
) -> Iterator[duckdb.DuckDBPyConnection]:
    global _MEMORY_CONN
    with _DB_LOCK:
        if conn is not None:
            yield conn
            return

        db_path = get_db_path()
        if db_path == ":memory:":
            if _MEMORY_CONN is None:
                _MEMORY_CONN = duckdb.connect(":memory:")
            yield _MEMORY_CONN
            return

        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        connection = duckdb.connect(db_path)
        try:
            yield connection
        finally:
            connection.close()


def init_db(conn: duckdb.DuckDBPyConnection | None = None) -> None:
    with get_connection(conn) as db:
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                order_id VARCHAR PRIMARY KEY,
                platform VARCHAR NOT NULL,
                order_date TIMESTAMP NOT NULL,
                subtotal DOUBLE NOT NULL,
                handling_fee DOUBLE NOT NULL,
                delivery_fee DOUBLE NOT NULL,
                surge_fee DOUBLE NOT NULL,
                tax DOUBLE NOT NULL,
                discount DOUBLE NOT NULL,
                grand_total DOUBLE NOT NULL,
                needs_review BOOLEAN NOT NULL DEFAULT FALSE,
                file_hash VARCHAR UNIQUE NOT NULL
            )
            """
        )
        columns = {row[1] for row in db.execute("PRAGMA table_info('orders')").fetchall()}
        if "receipt_number" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN receipt_number VARCHAR")
            db.execute("UPDATE orders SET receipt_number = order_id WHERE NOT contains(order_id, '-REVIEW-')")
        if "extraction_method" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN extraction_method VARCHAR DEFAULT 'unknown'")
            db.execute("UPDATE orders SET extraction_method = 'sample' WHERE starts_with(file_hash, 'demo-')")
        if "receipt_month_day" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN receipt_month_day VARCHAR")
        if "item_suggestions" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN item_suggestions VARCHAR DEFAULT '[]'")
        if "review_reasons" not in columns:
            db.execute("ALTER TABLE orders ADD COLUMN review_reasons VARCHAR DEFAULT '[]'")
        db.execute(
            """
            CREATE TABLE IF NOT EXISTS line_items (
                id VARCHAR PRIMARY KEY,
                order_id VARCHAR NOT NULL,
                raw_name VARCHAR NOT NULL,
                canonical_name VARCHAR NOT NULL,
                quantity DOUBLE NOT NULL,
                unit_price DOUBLE NOT NULL,
                total_price DOUBLE NOT NULL,
                FOREIGN KEY (order_id) REFERENCES orders(order_id)
            )
            """
        )


def file_hash_exists(
    file_hash: str, conn: duckdb.DuckDBPyConnection | None = None
) -> bool:
    with get_connection(conn) as db:
        row = db.execute(
            "SELECT 1 FROM orders WHERE file_hash = ? LIMIT 1",
            [file_hash],
        ).fetchone()
        return row is not None


def insert_order(
    order: ParsedOrder, conn: duckdb.DuckDBPyConnection | None = None
) -> None:
    with get_connection(conn) as db:
        receipt_number = order.receipt_number or (order.order_id if "-REVIEW-" not in order.order_id else None)
        if receipt_number and db.execute("SELECT 1 FROM orders WHERE platform = ? AND lower(receipt_number) = lower(?)", [order.platform, receipt_number]).fetchone():
            raise duckdb.ConstraintException("Receipt number already exists for this platform")
        db.begin()
        try:
            db.execute(
                """
                INSERT INTO orders (
                    order_id,
                    platform,
                    order_date,
                    subtotal,
                    handling_fee,
                    delivery_fee,
                    surge_fee,
                    tax,
                    discount,
                    grand_total,
                    needs_review,
                    file_hash, receipt_number, extraction_method, review_reasons, item_suggestions, receipt_month_day
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    order.order_id,
                    order.platform,
                    order.order_date,
                    order.subtotal,
                    order.handling_fee,
                    order.delivery_fee,
                    order.surge_fee,
                    order.tax,
                    order.discount,
                    order.grand_total,
                    order.needs_review,
                    order.file_hash,
                    receipt_number, order.extraction_method, json.dumps(order.review_reasons),
                    json.dumps([item.model_dump() for item in order.item_suggestions]),
                    order.receipt_month_day,
                ],
            )

            for item in order.line_items:
                db.execute(
                    """
                    INSERT INTO line_items (
                        id,
                        order_id,
                        raw_name,
                        canonical_name,
                        quantity,
                        unit_price,
                        total_price
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    [
                        uuid.uuid4().hex,
                        order.order_id,
                        item.raw_name,
                        item.canonical_name,
                        item.quantity,
                        item.unit_price,
                        item.total_price,
                    ],
                )
            db.commit()
        except Exception:
            db.rollback()
            raise


def get_orders(
    needs_review: bool | None = None,
    limit: int | None = None,
    offset: int = 0,
    conn: duckdb.DuckDBPyConnection | None = None,
    order_id: str | None = None,
    platform: str | None = None,
    search: str | None = None,
) -> list[ParsedOrder]:
    with get_connection(conn) as db:
        conditions: list[str] = []
        params: list[object] = []
        if needs_review is not None:
            conditions.append("needs_review = ?")
            params.append(needs_review)

        if order_id is not None:
            conditions.append("order_id = ?")
            params.append(order_id)
        if platform is not None:
            conditions.append("platform = ?")
            params.append(platform)
        if search:
            conditions.append("(contains(lower(order_id), ?) OR contains(lower(coalesce(receipt_number, '')), ?) OR contains(lower(platform), ?) OR EXISTS (SELECT 1 FROM line_items li WHERE li.order_id = orders.order_id AND (contains(lower(li.raw_name), ?) OR contains(lower(li.canonical_name), ?))))")
            params.extend([search.lower()] * 5)
        where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
        limit_clause = ""
        if limit is not None:
            limit_clause = "LIMIT ? OFFSET ?"
            params.extend([limit, max(0, offset)])

        order_rows = db.execute(
            f"""
            SELECT
                order_id, platform, order_date, subtotal,
                handling_fee, delivery_fee, surge_fee, tax,
                discount, grand_total, needs_review, file_hash, receipt_number, extraction_method, review_reasons, item_suggestions, receipt_month_day
            FROM orders
            {where_clause}
            ORDER BY order_date DESC, order_id DESC
            {limit_clause}
            """,
            params,
        ).fetchall()

        if not order_rows:
            return []

        order_ids = [row[0] for row in order_rows]
        placeholders = ", ".join("?" for _ in order_ids)
        item_rows = db.execute(
            f"""
            SELECT order_id, raw_name, canonical_name, quantity, unit_price, total_price
            FROM line_items
            WHERE order_id IN ({placeholders})
            """,
            order_ids,
        ).fetchall()

        items_by_order: dict[str, list[LineItem]] = defaultdict(list)
        for item in item_rows:
            items_by_order[str(item[0])].append(
                LineItem(
                    raw_name=item[1],
                    canonical_name=item[2],
                    quantity=item[3],
                    unit_price=item[4],
                    total_price=item[5],
                )
            )

        return [
            ParsedOrder(
                order_id=row[0],
                platform=row[1],
                order_date=row[2],
                subtotal=row[3],
                handling_fee=row[4],
                delivery_fee=row[5],
                surge_fee=row[6],
                tax=row[7],
                discount=row[8],
                grand_total=row[9],
                needs_review=row[10],
                file_hash=row[11],
                receipt_number=row[12],
                extraction_method=row[13] or "unknown",
                review_reasons=json.loads(row[14] or "[]"),
                item_suggestions=json.loads(row[15] or "[]"),
                receipt_month_day=row[16],
                line_items=items_by_order.get(str(row[0]), []),
            )
            for row in order_rows
        ]


def update_order_review(
    order_id: str,
    needs_review: bool = False,
    subtotal: float | None = None,
    handling_fee: float | None = None,
    delivery_fee: float | None = None,
    surge_fee: float | None = None,
    tax: float | None = None,
    discount: float | None = None,
    grand_total: float | None = None,
    conn: duckdb.DuckDBPyConnection | None = None,
    line_items: list[LineItem] | None = None,
    order_date: object | None = None,
    receipt_number: str | None = None,
) -> bool:
    with get_connection(conn) as db:
        existing = db.execute(
            "SELECT 1 FROM orders WHERE order_id = ? LIMIT 1",
            [order_id],
        ).fetchone()
        if existing is None:
            return False

        order = get_orders(order_id=order_id, conn=db)[0]
        if receipt_number is not None:
            receipt_number = receipt_number.strip()
            if not receipt_number:
                raise ValueError("Receipt number cannot be blank")
            if db.execute("SELECT 1 FROM orders WHERE platform = ? AND lower(receipt_number) = lower(?) AND order_id <> ?", [order.platform, receipt_number, order_id]).fetchone():
                raise ValueError("This receipt number already exists for the same platform")
        if not needs_review:
            from validator import validate_order
            if ("Receipt number not found" in order.review_reasons or (order.receipt_number is None and "-REVIEW-" in order.order_id)) and not receipt_number:
                raise ValueError("Enter the receipt number from the original invoice")
            if (order.receipt_month_day or "Receipt date not found" in order.review_reasons) and order_date is None:
                raise ValueError("Enter the date from the original invoice")
            changes = {k: v for k, v in {
                "subtotal": subtotal, "handling_fee": handling_fee, "delivery_fee": delivery_fee,
                "surge_fee": surge_fee, "tax": tax, "discount": discount, "grand_total": grand_total,
                "line_items": line_items, "order_date": order_date, "receipt_number": receipt_number
            }.items() if v is not None}
            candidate = order.model_copy(update={**changes, "review_reasons": [], "needs_review": False})
            if not validate_order(candidate)[0] or not candidate.line_items:
                raise ValueError("; ".join(candidate.review_reasons) or "Receipt must reconcile before approval")
            if abs(candidate.subtotal - sum(i.total_price for i in candidate.line_items)) > 1:
                raise ValueError("Subtotal must reconcile with line items")

        assignments = ["needs_review = ?", "review_reasons = ?"]
        reasons = order.review_reasons if needs_review else []
        if order_date is not None:
            assignments.append("receipt_month_day = NULL")
            reasons = [r for r in reasons if r not in ("Receipt date not found", "Receipt year missing")
                       and not r.startswith("Order shows a month and day")]
        params: list[object] = [needs_review, json.dumps(reasons)]

        if not needs_review:
            assignments.append("item_suggestions = '[]'")

        optional_fields = {
            "subtotal": subtotal,
            "handling_fee": handling_fee,
            "delivery_fee": delivery_fee,
            "surge_fee": surge_fee,
            "tax": tax,
            "discount": discount,
            "grand_total": grand_total,
            "order_date": order_date,
            "receipt_number": receipt_number,
        }
        for column, value in optional_fields.items():
            if value is not None:
                assignments.append(f"{column} = ?")
                params.append(value)

        params.append(order_id)
        query = f"UPDATE orders SET {', '.join(assignments)} WHERE order_id = ?"
        db.begin()
        try:
            db.execute(query, params)
            if line_items is not None:
                db.execute("DELETE FROM line_items WHERE order_id = ?", [order_id])
                for item in line_items:
                    db.execute("INSERT INTO line_items VALUES (?, ?, ?, ?, ?, ?, ?)",
                               [uuid.uuid4().hex, order_id, item.raw_name, item.canonical_name,
                                item.quantity, item.unit_price, item.total_price])
            db.commit()
        except Exception:
            db.rollback()
            raise
        return True


def clear_all_orders(conn: duckdb.DuckDBPyConnection | None = None, *, expected_count: int | None = None) -> int:
    with get_connection(conn) as db:
        db.begin()
        try:
            count = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
            if expected_count is not None and count != expected_count:
                raise ValueError("Receipt count changed. Refresh the ledger and try again.")
            # DuckDB still sees deleted child keys until commit. Recreate the
            # empty child table so the full reset can roll back as one unit.
            db.execute("DROP TABLE line_items")
            db.execute("DELETE FROM orders")
            init_db(db)
            db.commit()
            return count
        except Exception:
            db.rollback()
            raise

def clear_demo_orders() -> None:
    """Only remove the seeded sample dataset; never touch uploaded receipts."""
    with get_connection() as db:
        db.execute("DELETE FROM line_items WHERE order_id IN (SELECT order_id FROM orders WHERE starts_with(file_hash, 'demo-'))")
        db.execute("DELETE FROM orders WHERE starts_with(file_hash, 'demo-')")

def delete_order(order_id: str) -> bool:
    with get_connection() as db:
        if not db.execute("SELECT 1 FROM orders WHERE order_id = ?", [order_id]).fetchone():
            return False
        db.execute("DELETE FROM line_items WHERE order_id = ?", [order_id])
        db.execute("DELETE FROM orders WHERE order_id = ?", [order_id])
        return True
