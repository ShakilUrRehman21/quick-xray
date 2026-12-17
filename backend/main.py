from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import os
import tempfile
from contextlib import asynccontextmanager
from typing import AsyncIterator

import duckdb
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from starlette.concurrency import run_in_threadpool

from analytics import get_inflation_stats, get_monthly_fee_stats, get_overview_stats
from db import (
    clear_all_orders,
    file_hash_exists,
    get_orders,
    init_db,
    insert_order,
    update_order_review,
)
from models import LineItem, ParsedOrder, ReviewUpdate, UploadResponse
from parsers import PARSERS
from parsers.common import extract_text_from_pdf
from parsers.normalizer import normalize_item_name
from validator import validate_order


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="quick-xray", version="0.1.0", lifespan=lifespan)

_cors_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_origin_regex=r"https://.*\.vercel\.app",
    allow_credentials=True,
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


def _process_pdf_upload(content: bytes, file_hash: str) -> UploadResponse:
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp.write(content)
            tmp_path = tmp.name

        text = extract_text_from_pdf(tmp_path)

        parser = next((p for p in PARSERS if p.can_parse(text)), None)
        if parser is None:
            raise HTTPException(
                status_code=422,
                detail="No matching parser found for this invoice",
            )

        order = parser.parse(tmp_path, text)
        order.file_hash = file_hash
        is_valid, delta = validate_order(order)

        try:
            insert_order(order)
        except duckdb.ConstraintException as exc:
            raise HTTPException(
                status_code=409,
                detail=f"Duplicate invoice: {exc}",
            ) from exc

        return UploadResponse(order=order, is_valid=is_valid, delta=delta)
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


@app.post("/upload", response_model=UploadResponse)
async def upload_invoice(file: UploadFile = File(...)) -> UploadResponse:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds {MAX_UPLOAD_BYTES // (1024 * 1024)} MB limit",
        )

    if not content.lstrip().startswith(b"%PDF-"):
        raise HTTPException(
            status_code=400,
            detail="Invalid PDF file: missing %PDF- header",
        )

    file_hash = hashlib.sha256(content).hexdigest()
    if file_hash_exists(file_hash):
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate invoice: file_hash {file_hash} already exists",
        )

    return await run_in_threadpool(_process_pdf_upload, content, file_hash)


@app.get("/orders", response_model=list[ParsedOrder])
def list_orders(
    needs_review: bool | None = Query(default=None),
    limit: int | None = Query(default=None, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
) -> list[ParsedOrder]:
    return get_orders(needs_review=needs_review, limit=limit, offset=offset)


@app.patch("/orders/{order_id}/review")
def patch_order_review(order_id: str, payload: ReviewUpdate) -> dict[str, object]:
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
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Order not found")
    return {"order_id": order_id, "needs_review": payload.needs_review}


@app.get("/stats/overview")
def stats_overview() -> dict[str, float | int]:
    return get_overview_stats()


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
        )
        insert_order(order)
        inserted += 1

    return {"inserted": inserted}


@app.delete("/demo/reset")
def reset_demo_orders() -> dict[str, str]:
    clear_all_orders()
    return {"status": "cleared"}
