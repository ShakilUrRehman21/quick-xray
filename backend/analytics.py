from __future__ import annotations

from collections import defaultdict
from typing import Any

import duckdb

from db import get_connection


def get_overview_stats(
    conn: duckdb.DuckDBPyConnection | None = None,
) -> dict[str, float | int]:
    with get_connection(conn) as db:
        row = db.execute(
            """
            SELECT
                COALESCE(SUM(grand_total), 0.0) AS total_spend,
                COUNT(*) AS total_orders,
                COALESCE(SUM(handling_fee + delivery_fee + surge_fee), 0.0) AS total_hidden_fees,
                COALESCE(SUM(CASE WHEN needs_review THEN 1 ELSE 0 END), 0) AS needs_review_count
            FROM orders
            """
        ).fetchone()

    total_spend = round(float(row[0]), 2) if row else 0.0
    total_orders = int(row[1]) if row else 0
    total_hidden_fees = round(float(row[2]), 2) if row else 0.0
    needs_review_count = int(row[3]) if row else 0
    hidden_fee_pct = (
        round((total_hidden_fees / total_spend) * 100.0, 2) if total_spend > 0 else 0.0
    )

    return {
        "total_spend": total_spend,
        "total_orders": total_orders,
        "total_hidden_fees": total_hidden_fees,
        "hidden_fee_pct": hidden_fee_pct,
        "needs_review_count": needs_review_count,
    }


def get_monthly_fee_stats(
    conn: duckdb.DuckDBPyConnection | None = None,
) -> list[dict[str, str | float]]:
    with get_connection(conn) as db:
        rows = db.execute(
            """
            SELECT
                strftime(order_date, '%Y-%m') AS month,
                platform,
                ROUND(COALESCE(SUM(handling_fee), 0.0), 2) AS handling_fee,
                ROUND(COALESCE(SUM(delivery_fee), 0.0), 2) AS delivery_fee,
                ROUND(COALESCE(SUM(surge_fee), 0.0), 2) AS surge_fee,
                ROUND(COALESCE(SUM(discount), 0.0), 2) AS discount
            FROM orders
            GROUP BY strftime(order_date, '%Y-%m'), platform
            ORDER BY month ASC, platform ASC
            """
        ).fetchall()

    return [
        {
            "month": str(row[0]),
            "platform": str(row[1]),
            "handling_fee": float(row[2]),
            "delivery_fee": float(row[3]),
            "surge_fee": float(row[4]),
            "discount": float(row[5]),
        }
        for row in rows
    ]


def get_inflation_stats(
    conn: duckdb.DuckDBPyConnection | None = None,
) -> list[dict[str, Any]]:
    with get_connection(conn) as db:
        rows = db.execute(
            """
            SELECT
                li.canonical_name,
                o.order_date,
                o.platform,
                li.unit_price
            FROM line_items li
            JOIN orders o ON li.order_id = o.order_id
            WHERE li.canonical_name IN (
                SELECT canonical_name
                FROM line_items
                GROUP BY canonical_name
                HAVING COUNT(*) >= 2
            )
            ORDER BY li.canonical_name ASC, o.order_date ASC, o.order_id ASC
            """
        ).fetchall()

    grouped: dict[str, list[tuple[Any, str, float]]] = defaultdict(list)
    for canonical_name, order_date, platform, unit_price in rows:
        grouped[str(canonical_name)].append((order_date, str(platform), float(unit_price)))

    results: list[dict[str, Any]] = []
    for canonical_name, entries in grouped.items():
        first_price = entries[0][2]
        latest_price = entries[-1][2]
        pct_change = (
            round(((latest_price - first_price) / first_price) * 100.0, 2)
            if first_price > 0
            else 0.0
        )
        cheapest_entry = min(entries, key=lambda e: e[2])

        results.append(
            {
                "canonical_name": canonical_name,
                "purchase_count": len(entries),
                "first_unit_price": round(first_price, 2),
                "latest_unit_price": round(latest_price, 2),
                "pct_change": pct_change,
                "cheapest_platform": cheapest_entry[1],
                "history": [
                    {
                        "date": entry[0].isoformat()
                        if hasattr(entry[0], "isoformat")
                        else str(entry[0]),
                        "platform": entry[1],
                        "unit_price": round(entry[2], 2),
                    }
                    for entry in entries
                ],
            }
        )

    return results
