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
    boxes: list[list] = field(default_factory=list, repr=False)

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


def _column_price(token: str) -> str | None:
    token = token.strip()
    if _STANDALONE_MONEY_RE.fullmatch(token):
        return token
    # OCR can turn the currency symbol into a single letter or punctuation.
    match = re.fullmatch(rf"([-+]?)\s*[^\d\s.,+%-]\s*({_NUMBER})", token)
    return match[1] + match[2] if match else None


def _price_digits(crop: Image.Image) -> Image.Image | None:
    """Isolate digits only when the leading glyph has two rupee bars and a thin leg."""
    mask = np.asarray(crop) < 185
    height = crop.height
    if height < 9:
        return None
    columns = mask.any(axis=0).astype(int)
    edges = np.flatnonzero(np.diff(np.pad(columns, 1)))
    for start, end in edges.reshape(-1, 2)[:2]:
        glyph = mask[:, start:end]
        if not glyph[:height // 3].any() and glyph.sum(axis=0).max() < height * .3:
            continue  # leading minus
        if not .4 * height <= end - start <= .8 * height or end >= crop.width - 1:
            return None
        density = glyph.mean(axis=1)
        if (density[:height // 5].max() >= .8
                and density[height // 4:height // 2].max() >= .75
                and density[height // 8:height // 3].min() < .6
                # A numeral such as 5 can have two bars, but its bowl also
                # spans the bottom of the glyph. A rupee leg stays narrow.
                and density[height * 4 // 5:].max() < .7
                and density[height * 2 // 3:].mean() < .48):
            return crop.crop((int(end), 0, crop.width, height))
        break
    return None


def _align_bill_prices(result: list, image: Image.Image) -> list:
    """Use the right edge shared by price boxes to repair misaligned or missed values."""
    def bounds(entry):
        xs, ys = zip(*entry[0])
        return min(xs), max(xs), statistics.mean(ys), max(ys) - min(ys)

    boxes = sorted(result, key=lambda entry: bounds(entry)[2])
    header = next((i for i, entry in enumerate(boxes)
                   if re.sub(r"[^a-z]", "", entry[1].lower()) == "billdetails"), None)
    if header is None:
        return result
    body = boxes[header + 1:]
    prices = [entry for entry in body if bounds(entry)[0] > image.width / 2
              and _column_price(entry[1]) is not None]
    if len(prices) < 2:
        return result
    edge = statistics.median(bounds(entry)[1] for entry in prices)
    height = max(1, statistics.median(bounds(entry)[3] for entry in prices))
    prices = [entry for entry in prices if abs(bounds(entry)[1] - edge) <= height]
    if len(prices) < 2:
        return result
    left = min(bounds(entry)[0] for entry in prices) - height
    output = list(result)
    # Only normalize a currency-like glyph inside the observed price column.
    for price in prices:
        output.remove(price)
        output.append((price[0], _column_price(price[1]), price[2]))
    # Use a small sample of aligned rows to estimate the label/price baseline shift.
    offsets = []
    for row in body[:48]:
        _, right, y, _ = bounds(row)
        if right < left:
            offsets.extend(dy for p in prices[:48] if abs(dy := bounds(p)[2] - y) < height * .5)
    offset = statistics.median(offsets) if offsets else 0
    used = set()
    crops, positions = [], []
    for entry in body:
        label = entry[1].strip()
        _, right, y, h = bounds(entry)
        compact = re.sub(r"[^a-z]", "", label.lower())
        discount = compact.startswith(("discount", "extradiscount"))
        total = compact.endswith("billtotal")
        if right >= left or not (re.search(r"[x×]\s*\d+\s*$", label, re.I) or classify_fee(label)
                                 or discount or total or compact in ("taxes", "subscriptiontax", "itemtotal")):
            continue
        if is_free_delivery(label):
            continue
        candidates = [price for price in prices if id(price) not in used
                      and abs(bounds(price)[2] - y) <= max(height, h) * .85]
        aligned = None
        center = y + offset
        if candidates:
            price = min(candidates, key=lambda p: abs(bounds(p)[2] - y))
            used.add(id(price))
            center = bounds(price)[2]
            normalized = _column_price(price[1])
            output.remove((price[0], normalized, price[2]))
            aligned = ([[x, py + y - center] for x, py in price[0]], normalized, price[2])
            output.append(aligned)
            if not (discount or total) or not re.fullmatch(r"[-+]?\d+(?:\.\d+)?", price[1]):
                continue
        elif any(bounds(p)[0] >= left and abs(bounds(p)[2]-y) < height for p in body):
            continue
        if len(crops) >= 24:
            continue
        x0, x1 = max(0, int(left)), min(image.width, int(edge + height / 2))
        y0, y1 = max(0, int(center - height * .65)), min(image.height, int(center + height * .65))
        if x1 <= x0 or y1 <= y0:
            continue
        crop = image.crop((x0, y0, x1, y1)).convert("L")
        ink = crop.point(lambda p: 255 if p < 185 else 0).getbbox()
        if not ink or ink[3] - ink[1] < height * .3:
            continue
        crop = crop.crop(ink)
        digits = _price_digits(crop)
        if aligned and digits is None:
            continue
        crop = ImageOps.expand(digits or crop, border=3, fill="white")
        crops.append(np.array(crop.convert("RGB")))
        positions.append(([[x0,y0], [x1,y0], [x1,y1], [x0,y1]], aligned, digits is not None))
    if crops:
        with _OCR_INFERENCE_LOCK:
            readings, _ = _get_ocr_engine().text_recognizer(crops)
        for (bbox, aligned, isolated), (token, score) in zip(positions, readings):
            value = _column_price(token)
            if value is None or float(score) < (.4 if isolated else .5):
                continue
            if aligned:
                # Only remove a spurious leading digit confirmed by the pixels.
                if not re.fullmatch(r"[-+]?\d" + re.escape(value), aligned[1]):
                    continue
                output.remove(aligned)
                bbox = aligned[0]
            output.append((bbox, value, score))
    return output


def _recheck_amounts(result: list, image: Image.Image) -> list:
    """Re-read uncertain standalone amounts with tighter margins. Never replace digits."""
    indices, crops = [], []
    for i, (box, text, score) in enumerate(result):
        if float(score) >= 0.6 or not re.fullmatch(r"[-+]?\d{1,8}\.\d{2}", text):
            continue
        xs, ys = zip(*box)
        left, top = max(0, int(min(xs))), max(0, int(min(ys)))
        right, bottom = min(image.width, int(max(xs))), min(image.height, int(max(ys)))
        if not (0 < right - left <= 512 and 0 < bottom - top <= 160):
            continue
        crop = image.crop((left, top, right, bottom)).convert("L")
        ink = crop.point(lambda p: 255 if p < 185 else 0).getbbox()
        if not ink or ink[3] - ink[1] < 8:
            continue
        indices.append(i)
        for margin in (2, 3):
            padded = ImageOps.expand(crop.crop(ink), border=margin, fill="white")
            crops.append(np.asarray(padded.convert("RGB")))
        if len(indices) == 12:
            break
    if not indices:
        return result
    with _OCR_INFERENCE_LOCK:
        readings, _ = _get_ocr_engine().text_recognizer(crops)
    output = list(result)
    for i, first, second in zip(indices, readings[::2], readings[1::2]):
        box, text, _ = result[i]
        confidence = min(float(first[1]), float(second[1]))
        if first[0] == second[0] == text and confidence >= 0.65:
            output[i] = (box, text, confidence)
    return output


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
    result = _recheck_amounts(result, image)
    result = _align_bill_prices(result, image)
    # Keep coordinates in memory for optional review suggestions on incomplete images.
    for points, token, _ in result:
        xs, ys = zip(*points)
        diagnostics.boxes.append([float(min(xs)), float(min(ys)), float(max(xs)), float(max(ys)), str(token)])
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

# Order-history screenshots may use month-first dates instead of invoice dates.
_DELIVERED_DATE_RE = re.compile(
    r"\b(?:order\s*delivered\s*on|ordered\s*on|order\s*placed\s*on|delivered\s*on|order\s*date)\s*[:\-]?\s*"
    r"([A-Za-z]{3,9})\s*(\d{1,2})(?!\d)(?:st|nd|rd|th)?"
    r"(?:[,\t ]+((?:19|20)\d{2})(?![\d:]|\s*[ap]m))?", re.IGNORECASE
)

_NUMBER = r"(?:[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3}|[0-9]+(?:,[0-9]{3})*)(?:\.[0-9]+)?"
_AMOUNT_RE = re.compile(
    rf"[-+]?(?:₹|INR|Rs\.?)?\s*({_NUMBER})"
)

_PIPE_ITEM_RE = re.compile(
    r"^(?:\d+[\.\)]\s*)?(.+?)\s*\|\s*Qty\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*(?:Unit|Price)\s*:\s*([0-9]+(?:\.[0-9]+)?)\s*\|\s*([0-9]+(?:\.[0-9]+)?)$",
    re.IGNORECASE,
)
_CURRENCY_MARKER = r"(?:₹|\?|₨|INR|Rs\.?|¥)"
_QTY_X_ITEM_RE = re.compile(
    rf"^(?:\d+[.\)]\s*)?(.+?)\s+[x×]\s*([0-9]+(?:\.[0-9]+)?)(?:\s+|(?={_CURRENCY_MARKER}))(?:{_CURRENCY_MARKER}\s*)?({_NUMBER})$",
    re.IGNORECASE,
)
_JOINED_ITEM_RE = re.compile(
    rf"^(?:\d+[.\)]\s*)?(.+?)[x×]\s*([0-9]+(?:\.[0-9]+)?)(?:\s+|(?={_CURRENCY_MARKER}))(?:{_CURRENCY_MARKER}\s*)?({_NUMBER})$",
    re.IGNORECASE,
)
_STANDALONE_MONEY_RE = re.compile(rf"^[-+]?\s*(?:{_CURRENCY_MARKER}\s*)?{_NUMBER}$", re.IGNORECASE)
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


def _receipt_date(text: str) -> tuple[datetime | None, str | None]:
    match = _DATE_RE.search(text)
    if match:
        raw_date = _MULTI_SPACE_RE.sub(" ", match.group(1).strip())
        for fmt in _DATE_FORMATS:
            try:
                return datetime.strptime(raw_date, fmt).replace(tzinfo=timezone.utc), None
            except ValueError:
                continue
    for delivered in _DELIVERED_DATE_RE.finditer(text):
        month, day, year = delivered.groups()
        # Validate even Feb 29 without assigning a year to the receipt.
        for fmt in ("%B %d %Y", "%b %d %Y"):
            try:
                parsed = datetime.strptime(f"{month} {day} {year or '2000'}", fmt)
            except ValueError:
                continue
            if year:
                return parsed.replace(tzinfo=timezone.utc), None
            return None, parsed.strftime("%m-%d")
    return None, None


def parse_order_date(text: str) -> tuple[datetime, bool]:
    parsed, _ = _receipt_date(text)
    return parsed or datetime.now(timezone.utc), parsed is not None


def classify_fee(label: str) -> str | None:
    lower = label.lower()
    if re.search(r"\b(?:address|instructions|date|time|estimated|slot|contact|phone)\b", lower):
        return None
    compact = re.sub(r"[^a-z]", "", lower)
    if re.match(r"^\d+\s*(?:months?|years?)\s*plan(?:\s*membership)?(?:\s|$)", lower):
        return "handling_fee"
    if any(k in compact for k in ("handling", "processingfee", "platformfee", "packagingcharge", "packagingfee", "restaurantpackaging", "packingfee", "conveniencefee")):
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
    if re.search(r"\bdelivery\s*(?:partner\s*)?(?:fee|charge|charges|cost)\b", lower) or lower.strip() == "delivery" or re.match(r"^delivery\s*[:\s]\s*[0-9]", lower) or "shipping charge" in lower or compact.startswith(("deliveryfee", "deliverycharge", "deliverycost")):
        return "delivery_fee"
    return None


def is_free_delivery(label: str) -> bool:
    """A crossed-out price is informational when the receipt expressly says free."""
    compact = re.sub(r"[^a-z]", "", label.lower())
    return bool(re.search(r"\bfree\s*$|\bfree\s+with\b|\bfree\s+delivery\b|\bdelivery\s+free\b|\bwaived\b", label, re.IGNORECASE) or "freewith" in compact or compact.endswith("free"))


def _bill_lines(text: str) -> list[str]:
    """Restrict app-history screenshots to their bill section and reconnect split price rows."""
    lines = [_MULTI_SPACE_RE.sub(" ", line.strip()) for line in text.splitlines() if line.strip()]
    compact = lambda line: re.sub(r"[^a-z]", "", line.lower())
    start = next((i for i, line in enumerate(lines) if compact(line) == "billdetails"), None)
    if start is None:
        return text.splitlines()
    end = next((i for i in range(start + 1, len(lines)) if compact(lines[i]).startswith(("allconversationthreads", "paymentandbillingrelatedquery", "reorder"))), len(lines))
    result = []
    for line in lines[start + 1:end]:
        if classify_fee(line) == "delivery_fee":
            line = _DISTANCE_RE.sub(" ", line).strip()
        if result and _STANDALONE_MONEY_RE.fullmatch(line):
            previous = result[-1]
            prev_compact = compact(previous)
            # A detached amount belongs to a recognizable bill row, not arbitrary text.
            if (re.search(r"[x×]\s*\d+(?:\.\d+)?$", previous, re.IGNORECASE)
                    or (not re.search(r"\d\s*$", previous) and (classify_fee(previous) or prev_compact.startswith(("itemtotal", "subtotal", "discount", "coupon", "tax", "billtotal", "paidviacashbilltotal"))))):
                result[-1] = previous + " " + line
                continue
        if result and line.lower() == "free" and classify_fee(result[-1]) == "delivery_fee":
            result[-1] += " FREE"
            continue
        result.append(line)
    # A second line such as "10 Pcs" is a pack description, not a purchase quantity.
    merged = []
    for line in result:
        if merged and re.fullmatch(
            r"(?:\d+\s*(?:pcs?|pieces?|servings?|ml|g|kg|litres?)"
            r"|(?:regular|small|medium|large|quarter|qtr|half|full)(?:\s*(?:\([^()]*\)|\[[^\]]*\]))?)",
            line, re.I,
        ):
            match = re.search(r"[x×]\s*\d+(?:\s+.*)?$", merged[-1], re.I)
            if match:
                merged[-1] = f"{merged[-1][:match.start()].strip()} ({line}) {match.group()}"
                continue
        merged.append(line)
    return merged


_DISTANCE_RE = re.compile(r"\d+(?:[.,]\d+)?\s*(?:kms?|kilomet(?:er|re)s?|miles?)\b", re.I)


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
            if label in {"tax", "taxes", "gst", "cgst", "sgst", "igst", "total tax"}:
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
                if not is_free_delivery(" ".join(cells)):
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


_COMPACT_RATE_HEADER = re.compile(
    r"(?:item|product|description|particulars)(?:name)?(?:qty|quantity)"
    r"(?:rate|unitprice|priceperunit)(?:amount|total)"
)
_MERGED_RATE_ROW = re.compile(
    r"^(?:\d+[.)]\s*)?(.+?)(?<![\d.,])(\d{1,4}\s*\d{1,7}\.\d{2})\s*(\d{1,8}\.\d{2})$"
)


def _recover_rate_row(line: str) -> LineItem | None:
    """Split joined quantity/rate/amount columns using exact integer paise."""
    match = _MERGED_RATE_ROW.fullmatch(line)
    if not match:
        return None
    name, fields, amount = match.groups()
    name = name.strip()
    if not any(c.isalpha() for c in name):
        return None
    total = int(amount.replace(".", ""))
    if not total:
        return None
    candidates = []
    for split in range(1, min(5, len(fields))):
        qty, rate = fields[:split], fields[split:].lstrip()
        if not re.fullmatch(r"[1-9]\d*", qty) or not re.fullmatch(r"(?:0|[1-9]\d{0,6})\.\d{2}", rate):
            continue
        price = int(rate.replace(".", ""))
        if int(qty) * price == total:
            candidates.append((int(qty), price))
    if len(candidates) != 1:
        return None
    quantity, price = candidates[0]
    name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", name)
    name = re.sub(r"(?i)(?<=[a-z])(\d+(?:\.\d+)?)\s*(kg|ml|g|l|pcs?)$", r" \1 \2", name)
    return LineItem(raw_name=name, canonical_name=normalize_item_name(name),
                    quantity=quantity, unit_price=price / 100, total_price=total / 100)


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
    app_bill = any(re.sub(r"[^a-z]", "", line.lower()) == "billdetails" for line in text.splitlines())

    for raw_line in _bill_lines(text):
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
        item_line = re.sub(r"(?i)((?<!\d)\d+(?:\.\d+)?\s*(?:ml|kg|g|l|pcs?|pack))(?=[x×]\s*\d)", r"\1 ", line)
        qty_x_match = _QTY_X_ITEM_RE.match(item_line)
        if qty_x_match is None and app_bill:
            joined = _JOINED_ITEM_RE.match(item_line)
            if joined and any(c.isalpha() for c in joined.group(1)):
                qty_x_match = joined
        if qty_x_match:
            raw_name = qty_x_match.group(1).strip()
            if app_bill or (item_line != line and " " not in raw_name):
                raw_name = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", raw_name)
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
        compact = re.sub(r"[^a-z]", "", lower)
        # OCR may flatten a digital invoice table into whitespace-separated rows.
        # Only enable this fallback after an explicit line-item header.
        if _COMPACT_RATE_HEADER.fullmatch(compact):
            text_table_columns = 3
            continue
        if (re.search(r"\b(?:item|product|description|particulars)\b", lower)
                and re.search(r"\b(?:qty|quantity)\b", lower)
                and re.search(r"\b(?:amount|total)\b", lower)):
            text_table_columns = 3 if re.search(r"\b(?:rate|unit price|price per unit)\b", lower) else 2
            continue
        # Footer totals usually contain the payable amount as their last number.
        # Ignore percentage-only lines and prevent later generic totals from overwriting explicit totals.
        fee_kind = classify_fee(lower)
        monetary_text = _DISTANCE_RE.sub(" ", line) if fee_kind else line
        if app_bill and fee_kind:
            # A struck-through old price can touch the current one in OCR.
            # Split only two complete, fixed-precision prices at the row end.
            monetary_text = re.sub(
                r"(?<![\d.,])(\d+\.\d{2})(\d+\.\d{2})$", r"\1 \2", monetary_text,
            )
        if app_bill and fee_kind == "handling_fee":
            monetary_text = re.sub(r"^\d+\s*(?=(?:months?|years?)\s*plan)", "", monetary_text, flags=re.I)
        if app_bill and compact.startswith(("discount", "extradiscount")):
            monetary_text = re.sub(r"\([^)]*\)", "", monetary_text)
        amounts = list(_AMOUNT_RE.finditer(monetary_text))
        amount = parse_float(amounts[-1].group(0)) if amounts else 0.0
        if fee_kind == "delivery_fee" and is_free_delivery(lower):
            continue
        if fee_kind is not None and amounts:
            if fee_kind == "handling_fee":
                handling_fee += amount
            elif fee_kind == "delivery_fee":
                delivery_fee += amount
            elif fee_kind == "surge_fee":
                surge_fee += amount
            continue

        if (re.search(r"\b(?:tax|taxes|gst)\b", lower) or compact == "subscriptiontax") and not re.search(
            r"\b(?:taxable|gstin|tax invoice|reverse charge)\b", lower
        ):
            if any(ch.isdigit() for ch in line):
                tax += amount
            continue

        if (re.search(r"\b(?:discount|coupon|promo|savings)\b", lower) or compact.startswith(("discountapplied", "extradiscount"))) and any(
            ch.isdigit() for ch in line
        ):
            discount += abs(amount)
            continue

        if (re.search(r"\b(?:subtotal|sub total|item total|items subtotal|basket value|cart total)\b", lower) or compact.startswith(("itemtotal", "itemssubtotal", "subtotal"))) and any(
            ch.isdigit() for ch in line
        ):
            subtotal = amount
            text_table_columns = None
            continue

        if (re.search(
            r"\b(?:grand total|total payable|bill total|net payable|paid amount|amount paid|amount payable|to pay|final amount)\b",
            lower,
        ) or compact.startswith(("billtotal", "paidviacashbilltotal", "grandtotal", "totalpayable", "amountpayable"))) and any(ch.isdigit() for ch in line):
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
            number = rf"({_NUMBER})"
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
            elif text_table_columns == 3:
                recovered = _recover_rate_row(line)
                if recovered is not None:
                    line_items.append(recovered)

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
    order_date, receipt_month_day = _receipt_date(extracted_text)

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

    summary = None
    if grand_total is None and re.search(r"bill\s*details", extracted_text, re.I):
        summary = re.search(rf"(?im)^delivered\s*,\s*\d+\s*[il1]tems?\s*,\s*(?:R|{_CURRENCY_MARKER})?\s*({_NUMBER})\s*$", extracted_text)
        if summary:
            grand_total = parse_float(summary[1])
    grand_total_found = grand_total is not None
    if grand_total is None:
        grand_total = round(
            subtotal + handling_fee + delivery_fee + surge_fee + tax - discount,
            2,
        )

    reasons = []
    for line in _bill_lines(extracted_text):
        if (classify_fee(line) == "delivery_fee" and not is_free_delivery(line)
                and not _AMOUNT_RE.search(_DISTANCE_RE.sub(" ", line))):
            reasons.append("Delivery price unreadable; verify the charge against the receipt")
            break
    if conflicting_totals:
        reasons.append("Text and table line totals disagree")
    if not id_found:
        reasons.append("Receipt number not found")
    if order_date is None:
        reasons.append("Receipt year missing" if receipt_month_day else "Receipt date not found")
    if summary:
        reasons.append("Total taken from the order summary. Check for missing bill rows.")
    if not grand_total_found:
        reasons.append("Printed grand total not found")
    if not line_items:
        reasons.append("No line items extracted")
    needs_review = bool(reasons)

    return ParsedOrder(
        order_id=order_id,
        platform=platform,
        order_date=order_date or datetime.now(timezone.utc),
        receipt_month_day=receipt_month_day,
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
