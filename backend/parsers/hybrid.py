"""Optional, offline review assistance for incomplete receipt images."""
import logging
import os
from pathlib import Path
import threading

from models import ItemSuggestion, ParsedOrder
from parsers.common import InvoiceDocument
from receipt_ml.suggest import infer

DATA = Path(os.getenv("QUICK_XRAY_ML_DATA", Path(__file__).resolve().parents[2] / "ml" / "data"))
_WORKER = threading.BoundedSemaphore(1)


def needs_items(order: ParsedOrder) -> bool:
    if not order.line_items:
        return True
    item_sum = sum(item.total_price for item in order.line_items)
    return order.subtotal - item_sum > 1 or 'Grand total does not reconcile' in order.review_reasons


def suggest_items(order: ParsedOrder, doc: InvoiceDocument, content: bytes) -> None:
    if not needs_items(order) or not doc.diagnostics.boxes or len(doc.diagnostics.boxes) > 1000:
        return
    folder = DATA / 'rounds'
    if not all((folder / f).is_file() for f in ('best.npz', 'config.json', 'vocabulary.json')):
        return
    payload = {'boxes': doc.diagnostics.boxes, 'text': doc.text,
               'existing': [item.raw_name for item in order.line_items]}
    languages = DATA / 'tessdata'
    multilingual = all((languages / f'{code}.traineddata').is_file() for code in ('eng','hin','kan'))
    try:
        with _WORKER:
            result = infer(payload, content if multilingual else b'', DATA)
        order.item_suggestions = [ItemSuggestion.model_validate(item) for item in result]
    except Exception as exc:
        # Optional model or OCR failures must not discard a parsed receipt.
        logging.getLogger(__name__).warning('Optional receipt suggestions unavailable (%s)', type(exc).__name__)
        return
    if order.item_suggestions:
        order.needs_review = True
