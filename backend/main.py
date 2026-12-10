from __future__ import annotations

import hashlib
import os
import tempfile
from contextlib import asynccontextmanager
from typing import AsyncIterator

import duckdb
from fastapi import FastAPI, File, HTTPException, Query, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from analytics import get_inflation_stats, get_monthly_fee_stats, get_overview_stats
from db import file_hash_exists, get_orders, init_db, insert_order, update_order_review
from models import ParsedOrder, ReviewUpdate, UploadResponse
from parsers import PARSERS
from parsers.common import extract_text_from_pdf
from validator import validate_order


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="quick-xray", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/upload", response_model=UploadResponse)
async def upload_invoice(file: UploadFile = File(...)) -> UploadResponse:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    file_hash = hashlib.sha256(content).hexdigest()
    if file_hash_exists(file_hash):
        raise HTTPException(
            status_code=409,
            detail=f"Duplicate invoice: file_hash {file_hash} already exists",
        )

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


@app.get("/orders", response_model=list[ParsedOrder])
def list_orders(
    needs_review: bool | None = Query(default=None),
) -> list[ParsedOrder]:
    return get_orders(needs_review=needs_review)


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
