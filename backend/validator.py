from __future__ import annotations

from math import isfinite
from models import ParsedOrder

TOLERANCE = 1.0


def validate_order(order: ParsedOrder) -> tuple[bool, float]:
    items_total = sum(item.total_price for item in order.line_items)
    computed_total = items_total + order.handling_fee + order.delivery_fee + order.surge_fee + order.tax - order.discount
    delta = round(computed_total - order.grand_total, 2)
    reasons = []
    if not order.line_items:
        reasons.append("No line items extracted")
    if not all(isfinite(v) and v >= 0 for v in (order.subtotal, order.grand_total, order.handling_fee, order.delivery_fee, order.surge_fee, order.tax, order.discount)):
        reasons.append("Invalid or negative monetary amount")
    if abs(items_total - order.subtotal) > TOLERANCE:
        reasons.append("Subtotal does not match line items")
    if abs(delta) > TOLERANCE:
        reasons.append("Grand total does not reconcile")
    if any(not i.raw_name.strip() or not isfinite(i.quantity) or i.quantity <= 0
           or not isfinite(i.unit_price) or i.unit_price < 0
           or not isfinite(i.total_price) or i.total_price < 0
           or abs(i.unit_price * i.quantity - i.total_price) > max(0.01, i.quantity * 0.005 + 0.01)
           for i in order.line_items):
        reasons.append("One or more line items have inconsistent quantity or price")
    if reasons:
        order.needs_review = True
        order.review_reasons = list(dict.fromkeys([*order.review_reasons, *reasons]))
    return not reasons, delta
