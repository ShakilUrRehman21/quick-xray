from __future__ import annotations

from models import ParsedOrder


def validate_order(order: ParsedOrder) -> tuple[bool, float]:
    items_total = sum(item.total_price for item in order.line_items)
    computed_total = (
        items_total
        + order.handling_fee
        + order.delivery_fee
        + order.surge_fee
        + order.tax
        - order.discount
    )
    delta = round(computed_total - order.grand_total, 2)
    is_valid = abs(delta) <= 1.0
    if not is_valid:
        order.needs_review = True
    return is_valid, delta
