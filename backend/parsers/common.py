from __future__ import annotations

import os
import re
import statistics
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from io import BytesIO
from typing import Literal

import numpy as np
import pdfplumber
import pypdfium2 as pdfium
from PIL import Image, ImageOps

from models import LineItem, ParsedOrder
from parsers.normalizer import normalize_item_name

_OCR_ENGINE = None
_OCR_LOCK = threading.Lock()
_OCR_INFERENCE_LOCK = threading.Lock()
MAX_PDF_PAGES = 60
MAX_IMAGE_PIXELS = 40_000_000
MAX_IMAGE_EDGE = 20_000
IMAGE_FORMATS = ("PNG", "JPEG", "WEBP")


class ImageLimitError(ValueError):
    pass


def _get_ocr_engine():
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        with _OCR_LOCK:
            if _OCR_ENGINE is None:
                from rapidocr_onnxruntime import RapidOCR

                _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


@dataclass
class OCRDiagnostics:
    scores: list[float] = field(default_factory=list)
    low_confidence_numeric: int = 0

    @property
    def uncertain(self) -> bool:
        return self.low_confidence_numeric > 0 or (bool(self.scores) and sum(s < 0.6 for s in self.scores) / len(self.scores) > 0.20)


@dataclass
class InvoiceDocument:
    text: str
    tables: list
    method: Literal["pdf", "ocr", "mixed"]
    diagnostics: OCRDiagnostics


def _recognize_image(image: Image.Image, retry_rotation: bool = True) -> list:
    enhanced = ImageOps.autocontrast(image.convert("L")).convert("RGB")
    engine = _get_ocr_engine()
    with _OCR_INFERENCE_LOCK:
        result, _ = engine(np.array(enhanced))
        if retry_rotation and sum(len(str(r[1])) for r in (result or [])) < 12:
            for angle in (90, 270):
                rotated, _ = engine(np.array(enhanced.rotate(angle, expand=True)))
                if sum(len(str(r[1])) * float(r[2]) for r in (rotated or [])) > sum(len(str(r[1])) * float(r[2]) for r in (result or [])):
                    result = rotated
    return result or []


def _ocr_result_to_text(result: list, diagnostics: OCRDiagnostics | None = None) -> str:
    boxes = []
    heights = []
    for bbox, box_text, score in result:
        if diagnostics is not None:
            diagnostics.scores.append(float(score))
            if float(score) < 0.6 and any(c.isdigit() for c in str(box_text)):
                diagnostics.low_confidence_numeric += 1
        ys = [pt[1] for pt in bbox]
        y_center = sum(ys) / 4.0
        box_height = max(ys) - min(ys)
        x_left = min(pt[0] for pt in bbox)
        heights.append(box_height)
        boxes.append((y_center, x_left, box_height, str(box_text)))
    row_tolerance = max(6.0, (statistics.median(heights) if heights else 20.0) * 0.55)
    boxes.sort(key=lambda b: (b[0], b[1]))
    lines = []
    for box in boxes:
        if not lines or abs(box[0] - statistics.median(b[0] for b in lines[-1])) > row_tolerance:
            lines.append([box])
        else:
            lines[-1].append(box)
    return "\n".join(" ".join(b[3] for b in sorted(line, key=lambda b: b[1])) for line in lines)


def extract_image_document(content: bytes) -> InvoiceDocument:
    """Decode an image safely; preserve readable text on tall screenshots by OCRing overlapping strips."""
    try:
        with Image.open(BytesIO(content), formats=IMAGE_FORMATS) as source:
            width, height = source.size
            if width * height > MAX_IMAGE_PIXELS or max(width, height) > MAX_IMAGE_EDGE:
                raise ImageLimitError("Image exceeds the 40 megapixel or 20,000 pixel edge limit")
            if getattr(source, "n_frames", 1) != 1:
                raise ValueError("Animated images are not supported")
            source.verify()
        with Image.open(BytesIO(content), formats=IMAGE_FORMATS) as source:
            source.load()
            image = ImageOps.exif_transpose(source)
            # Transparent screenshots need a white background, not black pixels.
            if "A" in image.getbands() or "transparency" in image.info:
                rgba = image.convert("RGBA")
                background = Image.new("RGB", rgba.size, "white")
                background.paste(rgba, mask=rgba.getchannel("A"))
                image = background
            else:
                image = image.convert("RGB")
    except Image.DecompressionBombError as exc:
        raise ImageLimitError("Image dimensions are too large") from exc

    diagnostics = OCRDiagnostics()
    width, height = image.size
    # Preserve screenshot width instead of shrinking the entire long scroll to a tiny thumbnail.
    if height > width * 2.5:
        scale = min(1.0, 1400 / width)
        if scale < 1:
            image = image.resize((max(1, round(width * scale)), max(1, round(height * scale))), Image.Resampling.LANCZOS)
        width, height = image.size
        tile_height, overlap = 1700, 240
        stride = tile_height - overlap
        result = []
        for top in range(0, height, stride):
            bottom = min(top + tile_height, height)
            # Select box centers from disjoint ownership regions; overlapping pixels aid recognition.
            low = top + (overlap / 2 if top else 0)
            high = bottom - (overlap / 2 if bottom < height else 0)
            for bbox, text, score in _recognize_image(image.crop((0, top, width, bottom)), retry_rotation=False):
                center = sum(pt[1] for pt in bbox) / 4 + top
                if low <= center < high:
                    result.append(([[pt[0], pt[1] + top] for pt in bbox], text, score))
            if bottom == height:
                break
    else:
        image.thumbnail((2400, 2400), Image.Resampling.LANCZOS)
        result = _recognize_image(image)
    return InvoiceDocument(_ocr_result_to_text(result, diagnostics), [], "ocr", diagnostics)


def _run_ocr_on_pdf(pdf_path: str, page_indices: set[int] | None = None, diagnostics: OCRDiagnostics | None = None) -> str:
    doc = pdfium.PdfDocument(pdf_path)
    page_texts: list[str] = []
    try:
        for idx, page in enumerate(doc):
            if page_indices is not None and idx not in page_indices:
                continue
            width, height = page.get_size()
            scale = min(2.5, 2400 / max(width, height))
            pil_image = page.render(scale=scale).to_pil()
            text = _ocr_result_to_text(_recognize_image(pil_image), diagnostics)
            if text:
                page_texts.append(text)
    finally:
        doc.close()

    return "\n".join(page_texts)


def _resolve_sparse_pages(pdf_path: str, pages: list[str]) -> str:
    sparse = {i for i, page in enumerate(pages) if len(page.strip()) < 30}
    if not sparse:
        return "\n".join(pages)
    if len(sparse) == len(pages):
        return _run_ocr_on_pdf(pdf_path)
    for i in sparse:
        recognized = _run_ocr_on_pdf(pdf_path, {i})
        if recognized.strip():
            pages[i] = recognized
    return "\n".join(pages)


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract digital text and OCR only pages with insufficient text."""
    with pdfplumber.open(pdf_path) as pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise ValueError("PDF has too many pages")
        pages = [page.extract_text() or "" for page in pdf.pages]
    return _resolve_sparse_pages(pdf_path, pages)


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
    return (-1 if match.group(0).lstrip().startswith("-") else 1) * float(match.group(1).replace(",", ""))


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
    if re.search(r"\b(?:address|instructions|date|time|estimated|slot|contact|phone)\b", lower):
        return None
    if any(k in lower for k in ("handling", "processing fee", "platform fee", "packaging charge", "packing fee", "convenience fee")):
        return "handling_fee"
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
            "peak hour",
            "weather fee",
        )
    ):
        return "surge_fee"
    if re.search(r"\bdelivery\s*(?:partner\s*)?(?:fee|charge|charges|cost)\b", lower) or lower.strip() == "delivery" or re.match(r"^delivery\s*[:\s]\s*[0-9]", lower) or "shipping charge" in lower:
        return "delivery_fee"
    return None


def extract_invoice_document(pdf_path: str, force_ocr: bool = False) -> InvoiceDocument:
    diagnostics = OCRDiagnostics()
    if force_ocr:
        return InvoiceDocument(_run_ocr_on_pdf(pdf_path, diagnostics=diagnostics), [], "ocr", diagnostics)
    with pdfplumber.open(pdf_path) as pdf:
        if len(pdf.pages) > MAX_PDF_PAGES:
            raise ValueError("PDF has too many pages")
        pages = [p.extract_text() or "" for p in pdf.pages]
        tables = []
        for page in pdf.pages:
            try:
                tables.extend(page.extract_tables() or [])
            except Exception:
                # A malformed table layout should not prevent text/OCR recovery.
                continue
    sparse = {i for i, page in enumerate(pages) if len(page.strip()) < 30}
    if not sparse:
        return InvoiceDocument("\n".join(pages), tables, "pdf", diagnostics)
    if len(sparse) == len(pages):
        return InvoiceDocument(_run_ocr_on_pdf(pdf_path, diagnostics=diagnostics), [], "ocr", diagnostics)
    for idx in sparse:
        recognized = _run_ocr_on_pdf(pdf_path, {idx}, diagnostics)
        if recognized.strip():
            pages[idx] = recognized
    return InvoiceDocument("\n".join(pages), tables, "mixed", diagnostics)


def extract_pdf_content(
    pdf_path: str, text: str
) -> tuple[str, list[list[list[str | None]]]]:
    tables: list[list[list[str | None]]] = []
    pages: list[str] = []
    if pdf_path and os.path.exists(pdf_path):
        with pdfplumber.open(pdf_path) as pdf:
            if len(pdf.pages) > MAX_PDF_PAGES:
                raise ValueError("PDF has too many pages")
            for page in pdf.pages:
                if not text:
                    pages.append(page.extract_text() or "")
                tables.extend(page.extract_tables() or [])
        if not text:
            text = _resolve_sparse_pages(pdf_path, pages)
    return text, tables


def _is_product_header(cell: str) -> bool:
    return any(word in cell for word in ("description", "item name", "product name", "particulars")) or cell in {"item", "product", "name", "items"}


def parse_invoice_tables(
    tables: list[list[list[str | None]]],
) -> tuple[list[LineItem], float, float, float, float, float, float | None] | None:
    line_items: list[LineItem] = []
    handling_fee = 0.0
    delivery_fee = 0.0
    surge_fee = 0.0
    tax = 0.0
    discount = 0.0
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
            if any(_is_product_header(c) for c in normalized_cells) and any(
                "total" in c or "amount" in c for c in normalized_cells
            ):
                header_idx = idx
                for col_i, cell in enumerate(normalized_cells):
                    if _is_product_header(cell):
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

            label = (name_val or first_cell).lower()
            if first_cell == "total" or label in {"total", "grand total", "total payable", "amount payable", "net payable"}:
                if row_total > 0:
                    grand_total = row_total
                continue

            if not name_val:
                continue
            if label in {"subtotal", "item total", "sub total"}:
                continue
            if re.search(r"\b(discount|coupon|savings)\b", label):
                discount += abs(row_total)
                continue
            if label in {"tax", "gst", "cgst", "sgst", "igst", "total tax"}:
                tax += row_total
                continue
            if _is_product_header(label):
                continue
            if not _AMOUNT_RE.search(cells[col_map["total"]] if col_map["total"] < len(cells) else ""):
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

            row_tax = 0.0
            for tax_col in ("cgst_inr", "sgst_inr", "cess_inr"):
                if tax_col in col_map and col_map[tax_col] < len(cells):
                    row_tax += parse_float(cells[col_map[tax_col]])

            if "taxable" in col_map and col_map["taxable"] < len(cells):
                item_total = parse_float(cells[col_map["taxable"]], row_total)
                tax += row_tax
            else:
                item_total = row_total

            unit_price = round(item_total / qty, 2) if qty > 0 else 0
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

    return line_items, handling_fee, delivery_fee, surge_fee, tax, discount, grand_total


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
    explicit_grand = False
    text_table_columns: int | None = None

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

        # OCR sometimes joins the quantity separator to a preceding size unit
        # (e.g. "500 mlx 1 33.00"). Only repair known numeric-unit suffixes,
        # rather than making whitespace optional for arbitrary product names.
        item_line = re.sub(r"(?i)(\b\d+(?:\.\d+)?\s*(?:ml|kg|g|l|pcs?|pack))(?=[x×]\s*\d)", r"\1 ", line)
        qty_x_match = _QTY_X_ITEM_RE.match(item_line)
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
        # OCR may flatten a digital invoice table into whitespace-separated rows.
        # Only enable this fallback after an explicit line-item header.
        if (re.search(r"\b(?:item|product|description|particulars)\b", lower)
                and re.search(r"\b(?:qty|quantity)\b", lower)
                and re.search(r"\b(?:amount|total)\b", lower)):
            text_table_columns = 3 if re.search(r"\b(?:rate|unit price|price per unit)\b", lower) else 2
            continue
        # Footer totals usually contain the payable amount as their last number.
        # Ignore percentage-only lines and prevent later generic totals from overwriting explicit totals.
        amounts = list(_AMOUNT_RE.finditer(line))
        amount = parse_float(amounts[-1].group(0)) if amounts else 0.0
        fee_kind = classify_fee(lower)
        if fee_kind is not None and any(ch.isdigit() for ch in line):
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
                tax += amount
            continue

        if re.search(r"\b(?:discount|coupon|promo|savings)\b", lower) and any(
            ch.isdigit() for ch in line
        ):
            discount += abs(amount)
            continue

        if re.search(r"\b(?:subtotal|sub total|item total|items subtotal|basket value|cart total)\b", lower) and any(
            ch.isdigit() for ch in line
        ):
            subtotal = amount
            text_table_columns = None
            continue

        if re.search(
            r"\b(?:grand total|total payable|bill total|net payable|paid amount|amount paid|amount payable|to pay|final amount)\b",
            lower,
        ) and any(ch.isdigit() for ch in line):
            grand_total = amount
            explicit_grand = True
            text_table_columns = None
            continue

        if not explicit_grand and lower.startswith("total ") and not re.match(r"total\s+(?:items?|qty|quantity|savings|tax|discount|cgst|sgst)\b",lower) and any(ch.isdigit() for ch in line):
            last_num = _AMOUNT_RE.findall(line)
            if last_num:
                grand_total = float(last_num[-1].replace(",", ""))
            text_table_columns = None
            continue

        if text_table_columns is not None:
            number = r"([0-9]+(?:,[0-9]{3})*(?:\.[0-9]+)?)"
            pattern = r"^(?:\d+[.)]\s*)?(.+?)" + (r"\s+" + number) * text_table_columns + r"$"
            match = re.match(pattern, line)
            if match:
                raw_name = match.group(1).strip()
                qty = float(match.group(2).replace(",", ""))
                total = float(match.group(text_table_columns + 1).replace(",", ""))
                if qty <= 0 or not any(c.isalpha() for c in raw_name):
                    continue
                price = (float(match.group(3).replace(",", "")) if text_table_columns == 3
                         else round(total / qty, 2))
                line_items.append(LineItem(raw_name=raw_name, canonical_name=normalize_item_name(raw_name),
                                           quantity=qty, unit_price=price, total_price=total))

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
    tables: list | None = None,
) -> ParsedOrder:
    if tables is None:
        extracted_text, tables = extract_pdf_content(pdf_path, text)
    else:
        extracted_text = text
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

    text_result = parse_invoice_text(extracted_text)
    line_items, handling_fee, delivery_fee, surge_fee, tax, discount, subtotal, grand_total = text_result
    parsed_table = parse_invoice_tables(tables) if tables else None
    conflicting_totals = False
    if parsed_table is not None:
        t_items, t_handling, t_delivery, t_surge, t_tax, t_discount, t_total = parsed_table
        conflicting_totals = bool(line_items) and len(t_items) == len(line_items) and abs(sum(i.total_price for i in t_items)-sum(i.total_price for i in line_items)) > 1
        # Tables usually preserve columns; footer fields frequently live outside the table.
        # Prefer a complete text parse when another (e.g. scanned) page adds items.
        if len(t_items) >= len(line_items):
            line_items = t_items
            handling_fee = t_handling or handling_fee
            delivery_fee = t_delivery or delivery_fee
            surge_fee = t_surge or surge_fee
            tax = t_tax or tax
            discount = t_discount or discount
            if grand_total is None:
                grand_total = t_total

    if subtotal is None:
        subtotal = round(sum(item.total_price for item in line_items), 2)

    grand_total_found = grand_total is not None
    if grand_total is None:
        grand_total = round(
            subtotal + handling_fee + delivery_fee + surge_fee + tax - discount,
            2,
        )

    reasons = []
    if conflicting_totals:
        reasons.append("Text and table line totals disagree")
    if not id_found:
        reasons.append("Receipt number not found")
    if not date_found:
        reasons.append("Receipt date not found")
    if not grand_total_found:
        reasons.append("Printed grand total not found")
    if not line_items:
        reasons.append("No line items extracted")
    needs_review = bool(reasons)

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
        review_reasons=reasons,
        receipt_number=order_id if id_found else None,
        file_hash="",
    )
