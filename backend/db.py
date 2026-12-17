from __future__ import annotations

from collections import defaultdict
from contextlib import contextmanager
import os
import threading
from typing import Iterator
import uuid

import duckdb

from models import LineItem, ParsedOrder

_MEMORY_CONN: duckdb.DuckDBPyConnection | None = None
_DB_LOCK = threading.RLock()


def get_db_path() -> str:
    return os.getenv("DB_PATH", "data.duckdb")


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
                    file_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
) -> list[ParsedOrder]:
    with get_connection(conn) as db:
        where_clause = ""
        params: list[object] = []
        if needs_review is not None:
            where_clause = "WHERE needs_review = ?"
            params.append(needs_review)

        limit_clause = ""
        if limit is not None:
            limit_clause = "LIMIT ? OFFSET ?"
            params.extend([limit, max(0, offset)])

        order_rows = db.execute(
            f"""
            SELECT
                order_id, platform, order_date, subtotal,
                handling_fee, delivery_fee, surge_fee, tax,
                discount, grand_total, needs_review, file_hash
            FROM orders
            {where_clause}
            ORDER BY order_date DESC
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
) -> bool:
    with get_connection(conn) as db:
        existing = db.execute(
            "SELECT 1 FROM orders WHERE order_id = ? LIMIT 1",
            [order_id],
        ).fetchone()
        if existing is None:
            return False

        assignments = ["needs_review = ?"]
        params: list[object] = [needs_review]

        optional_fields = {
            "subtotal": subtotal,
            "handling_fee": handling_fee,
            "delivery_fee": delivery_fee,
            "surge_fee": surge_fee,
            "tax": tax,
            "discount": discount,
            "grand_total": grand_total,
        }
        for column, value in optional_fields.items():
            if value is not None:
                assignments.append(f"{column} = ?")
                params.append(value)

        params.append(order_id)
        query = f"UPDATE orders SET {', '.join(assignments)} WHERE order_id = ?"
        db.execute(query, params)
        return True


def clear_all_orders(conn: duckdb.DuckDBPyConnection | None = None) -> None:
    with get_connection(conn) as db:
        db.execute("DELETE FROM line_items")
        db.execute("DELETE FROM orders")
