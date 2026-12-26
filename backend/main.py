from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import os
import tempfile
from contextlib import asynccontextmanager
from typing import AsyncIterator, Literal

import duckdb
from fastapi import FastAPI, File, HTTPException, Query, UploadFile, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.concurrency import run_in_threadpool

from analytics import get_inflation_stats, get_monthly_fee_stats, get_overview_stats, get_platform_stats, get_monthly_spend
from db import (
    clear_all_orders,
    clear_demo_orders,
    file_hash_exists,
    delete_order,
    get_orders,
    init_db,
    insert_order,
    update_order_review,
)
from models import LineItem, ParsedOrder, ReviewUpdate, UploadResponse
from parsers import PARSERS
from parsers.swiggy import matches_order_history
from parsers.common import ImageLimitError, InvoiceDocument, extract_image_document, extract_invoice_document
from parsers.normalizer import normalize_item_name
from parsers.hybrid import suggest_items
from validator import validate_order


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="quick-xray", version="0.1.0", lifespan=lifespan)

_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")
    if origin.strip()
]

@app.middleware("http")
async def protect_local_api(request: Request, call_next):
    # CORS alone does not prevent cross-origin form POSTs from reaching localhost.
    origin = request.headers.get("origin")
    if request.method not in {"GET", "HEAD", "OPTIONS"} and origin and origin not in _cors_origins:
        return JSONResponse({"detail": "Origin is not allowed"}, status_code=403)
    response = await call_next(request)
    response.headers["Cache-Control"] = "no-store"
    return response


app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "[::1]", "testserver"])
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root() -> dict[str, str]:
    return {"status": "ok", "service": "quick-xray", "docs": "/docs"}


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


MAX_UPLOAD_BYTES = 15 * 1024 * 1024


def _process_receipt_upload(content: bytes, file_hash: str, is_pdf: bool, platform_hint: str | None = None) -> UploadResponse:
    tmp_path: str | None = None
    try:
        try:
            if is_pdf:
                with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
                    tmp.write(content)
                    tmp_path = tmp.name
                document = extract_invoice_document(tmp_path)
            else:
                document = extract_image_document(content)
        except ImageLimitError as exc:
            raise HTTPException(status_code=413, detail=str(exc)) from exc
        except Exception as exc:
            message = "Could not read PDF; ensure it is a valid, unlocked invoice" if is_pdf else "Could not read image; use a valid, single-frame PNG, JPEG or WebP receipt"
            raise HTTPException(status_code=422, detail=message) from exc

        if not is_pdf and not document.text.strip():
            raise HTTPException(status_code=422, detail="No readable receipt text found. Try a clearer, well-lit image or screenshot.")

        def parse_document(doc: InvoiceDocument):
            matches = [p for p in PARSERS if p.can_parse(doc.text)]
            if platform_hint:
                chosen = next(p for p in PARSERS if p.platform == platform_hint)
                if len(matches) == 1 and matches[0].platform != platform_hint:
                    return None
            elif len(matches) == 1:
                chosen = matches[0]
            elif not matches and not is_pdf and matches_order_history(doc.text):
                chosen = next(p for p in PARSERS if p.platform == "swiggy")
            else:
                return None
            order = chosen.parse("", doc.text, doc.tables)
            if not matches and not platform_hint:
                order.needs_review = True
                order.review_reasons.append("Swiggy inferred from screen layout. Verify the platform.")
            if platform_hint and len(matches) != 1:
                order.needs_review = True
                order.review_reasons.append("Platform was selected manually; verify it against the original")
            order.extraction_method = doc.method
            if doc.diagnostics.uncertain:
                order.needs_review = True
                order.review_reasons.append("OCR contains low-confidence text; verify against the original")
            validate_order(order)
            if not is_pdf:
                suggest_items(order, doc, content)
            return order

        try:
            order = parse_document(document)
            # A digital text layer may contain headings but omit embedded receipt rows.
            # Retry with a full-page OCR pass, keeping it only on a clear improvement.
            if tmp_path and document.method != "ocr" and (order is None or order.needs_review):
                try:
                    alternative = parse_document(extract_invoice_document(tmp_path, force_ocr=True))
                    if alternative is not None and (order is None or (
                        alternative.platform == order.platform
                        and (not order.receipt_number or not alternative.receipt_number or alternative.receipt_number == order.receipt_number)
                        and len(alternative.line_items) >= len(order.line_items)
                        and len(alternative.review_reasons) < len(order.review_reasons)
                    )):
                        order = alternative
                except Exception:
                    pass  # Preserve the digital parse if the optional fallback fails.
        except Exception as exc:
            raise HTTPException(status_code=422, detail="Invoice could not be parsed; check the document layout") from exc
        if order is None:
            raise HTTPException(status_code=422, detail="Could not identify a supported platform. Choose the app manually and retry.")
        order.file_hash = file_hash
        # Store uploaded IDs in a platform namespace, while retaining the printed receipt number.
        order.order_id = f"{order.platform}:{order.order_id}"
        is_valid, delta = validate_order(order)

        try:
            insert_order(order)
        except duckdb.ConstraintException as exc:
            raise HTTPException(
                status_code=409,
                detail="Duplicate invoice or order ID already exists",
            ) from exc

        return UploadResponse(order=order, is_valid=is_valid, delta=delta)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/upload", response_model=UploadResponse)
async def upload_invoice(file: UploadFile = File(...), platform: Literal["blinkit", "zepto", "swiggy"] | None = Query(default=None)) -> UploadResponse:
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit",
        )

    is_pdf = content.lstrip().startswith(b"%PDF-")
    is_image = (content.startswith(b"\x89PNG\r\n\x1a\n") or content.startswith(b"\xff\xd8\xff")
                or (content.startswith(b"RIFF") and content[8:12] == b"WEBP"))
    if not is_pdf and not is_image:
        raise HTTPException(
            status_code=400,
            detail="Unsupported or invalid file. Upload a PDF, PNG, JPEG or WebP receipt.",
        )

    file_hash = hashlib.sha256(content).hexdigest()
    if file_hash_exists(file_hash):
        raise HTTPException(
            status_code=409,
            detail="Duplicate invoice: this file has already been imported",
        )

    return await run_in_threadpool(_process_receipt_upload, content, file_hash, is_pdf, platform)


@app.get("/orders", response_model=list[ParsedOrder])
def list_orders(
    needs_review: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    platform: str | None = Query(default=None, pattern="^(blinkit|zepto|swiggy)$"),
    search: str | None = Query(default=None, max_length=200),
) -> list[ParsedOrder]:
    return get_orders(needs_review=needs_review, limit=limit, offset=offset, platform=platform, search=search)


@app.patch("/orders/{order_id}/review")
def patch_order_review(order_id: str, payload: ReviewUpdate) -> dict[str, object]:
    try:
        updated = update_order_review(
            order_id=order_id,
            needs_review=payload.needs_review,
            subtotal=payload.subtotal,
            handling_fee=payload.handling_fee,
            delivery_fee=payload.delivery_fee,
            surge_fee=payload.surge_fee,
            tax=payload.tax,
            discount=payload.discount,
            grand_total=payload.grand_total,
            line_items=[item.to_line_item() for item in payload.line_items] if payload.line_items is not None else None,
            order_date=payload.order_date,
            receipt_number=payload.receipt_number,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not updated:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"order_id": order_id, "needs_review": payload.needs_review}


@app.delete("/orders")
def reset_ledger(expected_count: int = Query(..., ge=1)) -> dict[str, int]:
    try:
        return {"deleted": clear_all_orders(expected_count=expected_count)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.delete("/orders/{order_id}")
def remove_order(order_id: str):
    if not delete_order(order_id):
        raise HTTPException(status_code=404, detail="Order not found")
    return {"status": "deleted"}


@app.get("/stats/overview")
def stats_overview() -> dict[str, float | int]:
    return get_overview_stats()


@app.get("/stats/spend")
def stats_spend():
    return get_monthly_spend()


@app.get("/stats/platforms")
def stats_platforms():
    return get_platform_stats()


@app.get("/stats/fees")
def stats_fees() -> list[dict[str, str | float]]:
    return get_monthly_fee_stats()


@app.get("/stats/inflation")
def stats_inflation() -> list[dict[str, object]]:
    return get_inflation_stats()


@app.post("/demo/seed")
def seed_demo_orders() -> dict[str, int]:
    demo_specs = [
        ("DEMO-BLK-101", "blinkit", datetime(2025, 10, 4, 9, 30, tzinfo=timezone.utc), 4.0, 15.0, 0.0, 0.0, 10.0, False, [
            ("Amul Taaza Toned Milk 500 ml", 2, 27.0, 54.0),
            ("Tata Salt 1 kg", 1, 28.0, 28.0),
            ("Harvest Gold Brown Bread 400 g", 1, 45.0, 45.0),
        ]),
        ("DEMO-ZEP-102", "zepto", datetime(2025, 10, 16, 19, 15, tzinfo=timezone.utc), 5.0, 20.0, 10.0, 0.0, 5.0, False, [
            ("Amul Taaza Toned Milk 500ml", 2, 26.0, 52.0),
            ("Lay's Classic Salted Chips (Pack of 2)", 1, 40.0, 40.0),
            ("Farm Fresh Eggs (Pack of 6)", 1, 72.0, 72.0),
        ]),
        ("DEMO-SWG-103", "swiggy", datetime(2025, 10, 28, 21, 10, tzinfo=timezone.utc), 6.0, 25.0, 15.0, 0.0, 15.0, False, [
            ("Tata Salt (1 kg)", 1, 29.0, 29.0),
            ("Amul Butter 100 g", 2, 56.0, 112.0),
        ]),
        ("DEMO-BLK-104", "blinkit", datetime(2025, 11, 6, 11, 0, tzinfo=timezone.utc), 4.0, 0.0, 12.0, 0.0, 0.0, False, [
            ("Amul Taaza Toned Milk 500 ml", 2, 29.0, 58.0),
            ("Harvest Gold Brown Bread 400 g", 1, 48.0, 48.0),
        ]),
        ("DEMO-ZEP-105", "zepto", datetime(2025, 11, 19, 17, 45, tzinfo=timezone.utc), 5.0, 15.0, 8.0, 0.0, 10.0, False, [
            ("Tata Salt 1 kg", 1, 31.0, 31.0),
            ("Farm Fresh Eggs (Pack of 6)", 1, 78.0, 78.0),
            ("Amul Butter 100 g", 1, 58.0, 58.0),
        ]),
        ("DEMO-SWG-106", "swiggy", datetime(2025, 11, 29, 20, 30, tzinfo=timezone.utc), 6.0, 25.0, 20.0, 0.0, 12.0, False, [
            ("Amul Taaza Toned Milk 500 ml", 2, 30.0, 60.0),
            ("Lay's Classic Salted Chips (Pack of 2)", 2, 42.0, 84.0),
        ]),
        ("DEMO-BLK-107", "blinkit", datetime(2025, 12, 3, 10, 20, tzinfo=timezone.utc), 5.0, 15.0, 0.0, 121.88, 0.0, False, [
            ("GOBOULT X70 TWS Earbuds (Blue)(Box)(X70)", 1, 677.12, 677.12),
        ]),
        ("DEMO-SWG-108", "swiggy", datetime(2025, 12, 6, 22, 5, tzinfo=timezone.utc), 7.0, 20.0, 15.0, 0.0, 0.0, True, [
            ("Farm Fresh Eggs (Pack of 6)", 1, 84.0, 84.0),
            ("Amul Butter 100 g", 1, 60.0, 60.0),
        ]),
    ]

    inserted = 0
    for (
        order_id,
        platform,
        order_date,
        handling_fee,
        delivery_fee,
        surge_fee,
        tax,
        discount,
        needs_review,
        raw_items,
    ) in demo_specs:
        file_hash = f"demo-{order_id.lower()}"
        if file_hash_exists(file_hash):
            continue
        items = [
            LineItem(
                raw_name=name,
                canonical_name=normalize_item_name(name),
                quantity=float(qty),
                unit_price=unit_price,
                total_price=total_price,
            )
            for name, qty, unit_price, total_price in raw_items
        ]
        subtotal = round(sum(i.total_price for i in items), 2)
        grand_total = round(
            subtotal + handling_fee + delivery_fee + surge_fee + tax - discount, 2
        )
        if needs_review:
            grand_total = round(grand_total + 12.0, 2)
        order = ParsedOrder(
            order_id=order_id,
            platform=platform,  # type: ignore[arg-type]
            order_date=order_date,
            subtotal=subtotal,
            handling_fee=handling_fee,
            delivery_fee=delivery_fee,
            surge_fee=surge_fee,
            tax=tax,
            discount=discount,
            grand_total=grand_total,
            line_items=items,
            needs_review=needs_review,
            file_hash=file_hash,
            extraction_method="sample",
            receipt_number=order_id,
            review_reasons=["Grand total does not reconcile"] if needs_review else [],
        )
        insert_order(order)
        inserted += 1

    return {"inserted": inserted}


@app.delete("/demo/reset")
def reset_demo_orders() -> dict[str, str]:
    clear_demo_orders()
    return {"status": "cleared"}
