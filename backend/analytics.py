from __future__ import annotations

from collections import defaultdict
from typing import Any

import duckdb

from db import get_connection
from parsers.normalizer import extract_pack_unit


def get_overview_stats(
    conn: duckdb.DuckDBPyConnection | None = None,
) -> dict[str, float | int]:
    with get_connection(conn) as db:
        row = db.execute(
            """
            SELECT
                COALESCE(SUM(grand_total) FILTER (WHERE NOT needs_review), 0.0) AS total_spend,
                COUNT(*) AS total_orders,
                COALESCE(SUM(handling_fee + delivery_fee + surge_fee) FILTER (WHERE NOT needs_review), 0.0) AS total_hidden_fees,
                COALESCE(SUM(CASE WHEN needs_review THEN 1 ELSE 0 END), 0) AS needs_review_count,
                COUNT(*) FILTER (WHERE starts_with(file_hash, 'demo-')) AS demo_count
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
        "demo_count": int(row[4]) if row else 0,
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
            WHERE NOT needs_review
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


def get_platform_stats(conn: duckdb.DuckDBPyConnection | None = None) -> list[dict[str, Any]]:
    """Verified financial aggregates independent of receipt pagination."""
    with get_connection(conn) as db:
        rows = db.execute("""
            SELECT platform, COUNT(*), SUM(grand_total), SUM(handling_fee),
                   SUM(delivery_fee), SUM(surge_fee), SUM(discount)
            FROM orders WHERE NOT needs_review GROUP BY platform ORDER BY platform
        """).fetchall()
    keys = ("platform", "count", "spend", "handling", "delivery", "surge", "discount")
    return [dict(zip(keys, (row[0], row[1], *(round(float(x), 2) for x in row[2:])))) for row in rows]


def get_inflation_stats(conn: duckdb.DuckDBPyConnection | None = None) -> list[dict[str, Any]]:
    with get_connection(conn) as db:
        rows = db.execute("""
            SELECT li.canonical_name, li.raw_name, o.order_date, o.platform,
                   li.total_price, li.quantity, o.order_id
            FROM line_items li JOIN orders o ON li.order_id = o.order_id
            WHERE NOT o.needs_review AND li.quantity > 0 AND li.total_price > 0
                AND li.canonical_name <> ''
            ORDER BY li.canonical_name, o.order_date, o.order_id, li.id
        """).fetchall()

    grouped = defaultdict(list)
    for name, raw, date, platform, price, qty, order_id in rows:
        size, unit = extract_pack_unit(raw)
        grouped[name].append((date, platform, price, qty, order_id, size, unit))

    results = []
    for name, entries in grouped.items():
        units = {e[6] for e in entries}
        # Do not compare ambiguous or incompatible pack units.
        if len(units) != 1:
            continue
        unit = next(iter(units))
        purchases = {}
        for date, platform, price, qty, order_id, size, _ in entries:
            previous = purchases.get(order_id, (date, platform, 0.0, 0.0))
            purchases[order_id] = (date, platform, previous[2] + price, previous[3] + size * qty)
        if len(purchases) < 2:
            continue
        history = [(date, platform, total / amount) for date, platform, total, amount in purchases.values()]
        first, latest = history[0][2], history[-1][2]
        results.append({
            "canonical_name": name,
            "purchase_count": len(history),
            "first_unit_price": round(first, 2),
            "latest_unit_price": round(latest, 2),
            "pct_change": round((latest - first) / first * 100, 2),
            "comparable_unit": unit,
            "cheapest_platform": min(history, key=lambda p: p[2])[1],
            "history": [{"date": date.isoformat(), "platform": platform,
                         "unit_price": round(price, 2)} for date, platform, price in history],
        })
    return results

def get_monthly_spend(conn: duckdb.DuckDBPyConnection | None = None) -> list[dict[str, Any]]:
    with get_connection(conn) as db:
        rows = db.execute("""
            SELECT strftime(order_date, '%Y-%m'), SUM(grand_total),
                   SUM(handling_fee + delivery_fee + surge_fee), COUNT(*)
            FROM orders WHERE NOT needs_review GROUP BY 1 ORDER BY 1
        """).fetchall()
    return [{"month": row[0], "spend": round(row[1], 2), "fees": round(row[2], 2), "count": row[3]} for row in rows]
