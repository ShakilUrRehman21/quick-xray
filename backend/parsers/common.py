from __future__ import annotations

import os
import re
import statistics
import threading
import uuid
from datetime import datetime, timezone
from typing import Literal

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import ImageOps

from models import LineItem, ParsedOrder
from parsers.normalizer import normalize_item_name

_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        with _OCR_LOCK:
            if _OCR_ENGINE is None:
                from rapidocr_onnxruntime import RapidOCR

                _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def _run_ocr_on_pdf(pdf_path: str) -> str:
    engine = _get_ocr_engine()
    doc = pdfium.PdfDocument(pdf_path)
    page_texts: list[str] = []
    try:
        for page in doc:
            pil_image = page.render(scale=2.5).to_pil()
            enhanced = ImageOps.autocontrast(pil_image.convert("L")).convert("RGB")
            result, _ = engine(np.array(enhanced))
            if not result:
                continue

            boxes: list[tuple[float, float, float, str]] = []
            heights: list[float] = []
            for bbox, box_text, _ in result:
                ys = [pt[1] for pt in bbox]
                y_center = sum(ys) / 4.0
                box_height = max(ys) - min(ys)
                x_left = min(pt[0] for pt in bbox)
                heights.append(box_height)
                boxes.append((y_center, x_left, box_height, str(box_text)))

            median_h = statistics.median(heights) if heights else 20.0
            row_tolerance = max(6.0, median_h * 0.55)

            boxes.sort(key=lambda b: (b[0], b[1]))
            lines: list[list[tuple[float, float, float, str]]] = []
            for box in boxes:
                if not lines or abs(box[0] - lines[-1][0][0]) > row_tolerance:
                    lines.append([box])
                else:
                    lines[-1].append(box)

            for line_boxes in lines:
                line_boxes.sort(key=lambda b: b[1])
                page_texts.append(" ".join(b[3] for b in line_boxes))
    finally:
        doc.close()

    return "\n".join(page_texts)


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract text via pdfplumber, falling back to adaptive RapidOCR for image-only PDFs."""
    with pdfplumber.open(pdf_path) as pdf:
        text = "\n".join(page.extract_text() or "" for page in pdf.pages)

    if len(text.strip()) >= 30:
        return text
    return _run_ocr_on_pdf(pdf_path)


_MULTI_SPACE_RE = re.compile(r"\s+")

_ORDER_ID_RE = re.compile(
    r"(?:Order\s*(?:Id|ld)|Order\s*(?:Number|No\.?|#))\s*[:\-]?\s*([A-Za-z0-9\-]{3,})",
    re.IGNORECASE,
)
_INVOICE_NO_RE = re.compile(
    r"Invoice\s*(?:Number|No\.?)\s*[:\-]?\s*([A-Za-z0-9\-]{3,})",
    re.IGNORECASE,
)
_DATE_RE = re.compile(
    r"(?:Invoice\s*Date|Order\s*Date|Date)\s*[:\-]?\s*([0-9]{1,2}[-\s/][A-Za-z0-9]{2,9}[-\s/][0-9]{2,4}(?:\s+[0-9]{1,2}:[0-9]{2}(?:\s*[AP]M)?)?|[0-9]{4}-[0-9]{2}-[0-9]{2}(?:[T\s][0-9]{2}:[0-9]{2}(?::[0-9]{2})?)?)",
    re.IGNORECASE,
)

_DATE_FORMATS = (
    "%d-%b-%Y %H:%M",
    "%d-%b-%Y %I:%M %p",
    "%d-%b-%Y",
    "%d %b %Y %H:%M",
    "%d %b %Y",
    "%d-%B-%Y",
    "%d %B %Y",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
)

_AMOUNT_RE = re.compile(
    r"[-+]?(?:₹|INR|Rs\.?)?\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)"
)

_PIPE_ITEM_RE = re.compile(
    r"^(?:\d+[\.\)]\s*)?(.+?)\s*\|\s*Qty\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*(?:Unit|Price)\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*([0-9]+(?:\.[0-9]+)?)$",
    re.IGNORECASE,
)
_QTY_X_ITEM_RE = re.compile(
    r"^(?:\d+[\.\)]\s*)?(.+?)\s+[xX×]\s*([0-9]+(?:\.[0-9]+)?)\s+(?:₹|INR|Rs\.?)?\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)$"
)
_GST_ROW_RE = re.compile(
    r"^\d+\s+(?:\d{3,14}\s+)?(.+?)\s+([0-9]+\.[0-9]{2})\s+([0-9]+\.[0-9]{2})\s+([0-9]+(?:\.[0-9]+)?)\s+([0-9]+\.[0-9]{2})\s+[0-9]+\.[0-9]{2}\s+([0-9]+\.[0-9]{2})\s+[0-9]+\.[0-9]{2}\s+([0-9]+\.[0-9]{2})\s+[0-9]+\.[0-9]{2}\s+([0-9]+\.[0-9]{2})\s+([0-9]+\.[0-9]{2})$"
)


def parse_float(value: str | None, default: float = 0.0) -> float:
    if not value:
        return default
    match = _AMOUNT_RE.search(value.replace("\n", " "))
    if not match:
        return default
    return float(match.group(1).replace(",", ""))


def parse_order_id(text: str, default_prefix: str) -> tuple[str, bool]:
    match = _ORDER_ID_RE.search(text) or _INVOICE_NO_RE.search(text)
    if match:
        return match.group(1).strip(), True
    return f"{default_prefix}-REVIEW-{uuid.uuid4().hex[:6].upper()}", False


def parse_order_date(text: str) -> tuple[datetime, bool]:
    match = _DATE_RE.search(text)
    if not match:
        return datetime.now(timezone.utc), False
    raw_date = _MULTI_SPACE_RE.sub(" ", match.group(1).strip())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw_date, fmt).replace(tzinfo=timezone.utc), True
        except ValueError:
            continue
    return datetime.now(timezone.utc), False


def classify_fee(label: str) -> str | None:
    lower = label.lower()
    if any(k in lower for k in ("handling", "processing fee", "platform fee")):
        return "handling_fee"
    if "delivery" in lower:
        return "delivery_fee"
    if any(
        k in lower
        for k in (
            "surge",
            "rain",
            "high demand",
            "high-demand",
            "small cart",
            "small-cart",
            "late night",
        )
    ):
        return "surge_fee"
    return None


def extract_pdf_content(
    pdf_path: str, text: str
) -> tuple[str, list[list[list[str | None]]]]:
    extracted_text = text
    tables: list[list[list[str | None]]] = []
    if pdf_path and os.path.exists(pdf_path):
        with pdfplumber.open(pdf_path) as pdf:
            if not extracted_text:
                extracted_text = "\n".join(page.extract_text() or "" for page in pdf.pages)
            for page in pdf.pages:
                tables.extend(page.extract_tables() or [])
        if len(extracted_text.strip()) < 30:
            extracted_text = _run_ocr_on_pdf(pdf_path)
    return extracted_text, tables


def parse_invoice_tables(
    tables: list[list[list[str | None]]],
) -> tuple[list[LineItem], float, float, float, float, float | None] | None:
    line_items: list[LineItem] = []
    handling_fee = 0.0
    delivery_fee = 0.0
    surge_fee = 0.0
    tax = 0.0
    grand_total: float | None = None

    for table in tables:
        if not table or len(table) < 2:
            continue

        header_idx: int | None = None
        col_map: dict[str, int] = {}

        for idx, row in enumerate(table):
            normalized_cells = [
                _MULTI_SPACE_RE.sub(" ", (cell or "").strip().lower()) for cell in row
            ]
            if any("description" in c or "item" in c for c in normalized_cells) and any(
                "total" in c or "amount" in c for c in normalized_cells
            ):
                header_idx = idx
                for col_i, cell in enumerate(normalized_cells):
                    if "description" in cell or "item" in cell:
                        col_map.setdefault("name", col_i)
                    elif "qty" in cell or "quantity" in cell:
                        col_map.setdefault("qty", col_i)
                    elif "taxable" in cell:
                        col_map.setdefault("taxable", col_i)
                    elif "cgst (inr)" in cell or "cgst(inr)" in cell:
                        col_map.setdefault("cgst_inr", col_i)
                    elif "sgst (inr)" in cell or "sgst(inr)" in cell:
                        col_map.setdefault("sgst_inr", col_i)
                    elif "cess" in cell and "%" not in cell:
                        col_map.setdefault("cess_inr", col_i)
                    elif cell == "total" or "total" in cell or "amount" in cell:
                        col_map["total"] = col_i
                break

        if header_idx is None or "name" not in col_map or "total" not in col_map:
            continue

        for row in table[header_idx + 1 :]:
            cells = [_MULTI_SPACE_RE.sub(" ", (c or "").strip()) for c in row]
            if not any(cells):
                continue

            first_cell = cells[0].lower() if cells else ""
            name_val = cells[col_map["name"]] if col_map["name"] < len(cells) else ""
            row_total = parse_float(
                cells[col_map["total"]] if col_map["total"] < len(cells) else None
            )

            if first_cell == "total" or name_val.lower() == "total":
                if row_total > 0:
                    grand_total = row_total
                continue

            if not name_val:
                continue

            fee_kind = classify_fee(name_val)
            if fee_kind == "handling_fee":
                handling_fee += row_total
                continue
            if fee_kind == "delivery_fee":
                delivery_fee += row_total
                continue
            if fee_kind == "surge_fee":
                surge_fee += row_total
                continue

            qty = (
                parse_float(cells[col_map["qty"]], 1.0)
                if "qty" in col_map and col_map["qty"] < len(cells)
                else 1.0
            )
            if qty <= 0:
                qty = 1.0

            row_tax = 0.0
            for tax_col in ("cgst_inr", "sgst_inr", "cess_inr"):
                if tax_col in col_map and col_map[tax_col] < len(cells):
                    row_tax += parse_float(cells[col_map[tax_col]])

            if "taxable" in col_map and col_map["taxable"] < len(cells):
                item_total = parse_float(cells[col_map["taxable"]], row_total)
                tax += row_tax
            else:
                item_total = row_total

            unit_price = round(item_total / qty, 2)
            line_items.append(
                LineItem(
                    raw_name=name_val,
                    canonical_name=normalize_item_name(name_val),
                    quantity=qty,
                    unit_price=unit_price,
                    total_price=round(item_total, 2),
                )
            )

    if not line_items:
        return None

    return line_items, handling_fee, delivery_fee, surge_fee, tax, grand_total


def _is_wrapped_gst_continuation(line: str) -> bool:
    """Detect wrapped description/UPC fragments immediately following a GST row."""
    lower = line.lower()
    if lower.startswith("total") or lower.startswith("amount"):
        return False
    if re.match(r"^\d{1,5}$", line):
        return True
    if any(
        tok in lower
        for tok in ("hsn", "earbuds", "(box)", "(blue)", "(black)", "(white)")
    ):
        return True
    return False


def parse_invoice_text(
    text: str,
) -> tuple[
    list[LineItem], float, float, float, float, float, float | None, float | None
]:
    line_items: list[LineItem] = []
    handling_fee = 0.0
    delivery_fee = 0.0
    surge_fee = 0.0
    tax = 0.0
    discount = 0.0
    subtotal: float | None = None
    grand_total: float | None = None
    last_gst_item: LineItem | None = None

    for raw_line in text.splitlines():
        line = _MULTI_SPACE_RE.sub(" ", raw_line.strip())
        if not line:
            last_gst_item = None
            continue

        gst_match = _GST_ROW_RE.match(line)
        if gst_match:
            raw_name = gst_match.group(1).strip()
            qty = float(gst_match.group(4))
            taxable = float(gst_match.group(5))
            cgst_inr = float(gst_match.group(6))
            sgst_inr = float(gst_match.group(7))
            cess_inr = float(gst_match.group(8))
            tax += cgst_inr + sgst_inr + cess_inr
            item = LineItem(
                raw_name=raw_name,
                canonical_name=normalize_item_name(raw_name),
                quantity=qty,
                unit_price=round(taxable / qty, 2) if qty > 0 else taxable,
                total_price=round(taxable, 2),
            )
            line_items.append(item)
            last_gst_item = item
            continue

        if last_gst_item is not None and _is_wrapped_gst_continuation(line):
            if not re.match(r"^\d{1,5}$", line):
                combined_raw = f"{last_gst_item.raw_name} {line}".strip()
                last_gst_item.raw_name = combined_raw
                last_gst_item.canonical_name = normalize_item_name(combined_raw)
            continue
        last_gst_item = None

        pipe_match = _PIPE_ITEM_RE.match(line)
        if pipe_match:
            raw_name = pipe_match.group(1).strip()
            qty = float(pipe_match.group(2))
            unit_price = float(pipe_match.group(3))
            total_price = float(pipe_match.group(4))
            line_items.append(
                LineItem(
                    raw_name=raw_name,
                    canonical_name=normalize_item_name(raw_name),
                    quantity=qty,
                    unit_price=unit_price,
                    total_price=total_price,
                )
            )
            continue

        qty_x_match = _QTY_X_ITEM_RE.match(line)
        if qty_x_match:
            raw_name = qty_x_match.group(1).strip()
            qty = float(qty_x_match.group(2))
            total_price = float(qty_x_match.group(3).replace(",", ""))
            unit_price = round(total_price / qty, 2) if qty > 0 else total_price
            line_items.append(
                LineItem(
                    raw_name=raw_name,
                    canonical_name=normalize_item_name(raw_name),
                    quantity=qty,
                    unit_price=unit_price,
                    total_price=total_price,
                )
            )
            continue

        lower = line.lower()
        fee_kind = classify_fee(lower)
        if fee_kind is not None and any(ch.isdigit() for ch in line):
            amount = parse_float(line)
            if fee_kind == "handling_fee":
                handling_fee += amount
            elif fee_kind == "delivery_fee":
                delivery_fee += amount
            elif fee_kind == "surge_fee":
                surge_fee += amount
            continue

        if re.search(r"\b(?:tax|gst)\b", lower) and not re.search(
            r"\b(?:taxable|gstin|tax invoice|reverse charge)\b", lower
        ):
            if any(ch.isdigit() for ch in line):
                tax += parse_float(line)
            continue

        if re.search(r"\b(?:discount|coupon|promo|savings)\b", lower) and any(
            ch.isdigit() for ch in line
        ):
            discount += parse_float(line)
            continue

        if re.search(r"\b(?:subtotal|item total)\b", lower) and any(
            ch.isdigit() for ch in line
        ):
            subtotal = parse_float(line)
            continue

        if re.search(
            r"\b(?:grand total|total payable|bill total|net payable|paid amount|to pay)\b",
            lower,
        ) and any(ch.isdigit() for ch in line):
            grand_total = parse_float(line)
            continue

        if lower.startswith("total ") and any(ch.isdigit() for ch in line):
            last_num = _AMOUNT_RE.findall(line)
            if last_num:
                grand_total = float(last_num[-1].replace(",", ""))

    return (
        line_items,
        handling_fee,
        delivery_fee,
        surge_fee,
        tax,
        discount,
        subtotal,
        grand_total,
    )


def build_parsed_order(
    platform: Literal["blinkit", "zepto", "swiggy"],
    default_prefix: str,
    pdf_path: str,
    text: str,
) -> ParsedOrder:
    extracted_text, tables = extract_pdf_content(pdf_path, text)
    order_id, id_found = parse_order_id(extracted_text, default_prefix)
    order_date, date_found = parse_order_date(extracted_text)

    line_items: list[LineItem] = []
    handling_fee = 0.0
    delivery_fee = 0.0
    surge_fee = 0.0
    tax = 0.0
    discount = 0.0
    subtotal: float | None = None
    grand_total: float | None = None

    if tables:
        parsed_table = parse_invoice_tables(tables)
        if parsed_table is not None:
            (
                line_items,
                handling_fee,
                delivery_fee,
                surge_fee,
                tax,
                grand_total,
            ) = parsed_table

    if not line_items:
        (
            line_items,
            handling_fee,
            delivery_fee,
            surge_fee,
            tax,
            discount,
            subtotal,
            grand_total,
        ) = parse_invoice_text(extracted_text)

    if subtotal is None:
        subtotal = round(sum(item.total_price for item in line_items), 2)

    grand_total_found = grand_total is not None
    if grand_total is None:
        grand_total = round(
            subtotal + handling_fee + delivery_fee + surge_fee + tax - discount,
            2,
        )

    needs_review = not (
        id_found and date_found and grand_total_found and bool(line_items)
    )

    return ParsedOrder(
        order_id=order_id,
        platform=platform,
        order_date=order_date,
        subtotal=round(subtotal, 2),
        handling_fee=round(handling_fee, 2),
        delivery_fee=round(delivery_fee, 2),
        surge_fee=round(surge_fee, 2),
        tax=round(tax, 2),
        discount=round(discount, 2),
        grand_total=round(grand_total, 2),
        line_items=line_items,
        needs_review=needs_review,
        file_hash="",
    )
