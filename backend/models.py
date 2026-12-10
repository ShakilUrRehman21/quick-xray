from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator


class LineItem(BaseModel):
    raw_name: str
    canonical_name: str = ""
    quantity: float = 1.0
    unit_price: float = 0.0
    total_price: float

    @model_validator(mode="before")
    @classmethod
    def _coerce_legacy_name(cls, data: Any) -> Any:
        if isinstance(data, dict) and "raw_name" not in data and "name" in data:
            updated = dict(data)
            updated["raw_name"] = updated.pop("name")
            return updated
        return data

    @property
    def name(self) -> str:
        return self.raw_name


class ParsedOrder(BaseModel):
    order_id: str
    platform: Literal["blinkit", "zepto", "swiggy"]
    order_date: datetime
    subtotal: float = 0.0
    handling_fee: float = 0.0
    delivery_fee: float = 0.0
    surge_fee: float = 0.0
    tax: float = 0.0
    discount: float = 0.0
    grand_total: float
    line_items: list[LineItem] = Field(default_factory=list)
    needs_review: bool = False
    file_hash: str


class UploadResponse(BaseModel):
    order: ParsedOrder
    is_valid: bool
    delta: float
    message: str = "Order uploaded and parsed successfully"


class ReviewUpdate(BaseModel):
    needs_review: bool = False
    subtotal: float | None = None
    handling_fee: float | None = None
    delivery_fee: float | None = None
    surge_fee: float | None = None
    tax: float | None = None
    discount: float | None = None
    grand_total: float | None = None
