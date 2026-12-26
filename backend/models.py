from __future__ import annotations

from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, model_validator

NonnegativeMoney = Annotated[float, Field(ge=0, allow_inf_nan=False)]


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


class ItemSuggestion(BaseModel):
    raw_name: str = Field(min_length=1, max_length=500)
    quantity: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    total_price: NonnegativeMoney | None = None


class ParsedOrder(BaseModel):
    order_id: str
    platform: Literal["blinkit", "zepto", "swiggy"]
    order_date: datetime
    receipt_month_day: str | None = None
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
    receipt_number: str | None = None
    extraction_method: Literal["pdf", "ocr", "mixed", "sample", "unknown"] = "unknown"
    review_reasons: list[str] = Field(default_factory=list)
    item_suggestions: list[ItemSuggestion] = Field(default_factory=list)


class UploadResponse(BaseModel):
    order: ParsedOrder
    is_valid: bool
    delta: float
    message: str = "Order uploaded and parsed successfully"


class ReviewLineItem(BaseModel):
    raw_name: str = Field(min_length=1, max_length=500)
    quantity: Annotated[float, Field(gt=0, allow_inf_nan=False)]
    total_price: NonnegativeMoney

    def to_line_item(self) -> LineItem:
        from parsers.normalizer import normalize_item_name
        name = self.raw_name.strip()
        if not name:
            raise ValueError("Item name cannot be blank")
        return LineItem(raw_name=name, canonical_name=normalize_item_name(name),
                        quantity=self.quantity, total_price=self.total_price,
                        unit_price=round(self.total_price / self.quantity, 2))


class ReviewUpdate(BaseModel):
    needs_review: bool = False
    subtotal: NonnegativeMoney | None = None
    handling_fee: NonnegativeMoney | None = None
    delivery_fee: NonnegativeMoney | None = None
    surge_fee: NonnegativeMoney | None = None
    tax: NonnegativeMoney | None = None
    discount: NonnegativeMoney | None = None
    grand_total: NonnegativeMoney | None = None
    line_items: list[ReviewLineItem] | None = Field(default=None, max_length=2000)
    order_date: datetime | None = None
    receipt_number: str | None = Field(default=None, min_length=1, max_length=200)
