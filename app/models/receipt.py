"""Provisional OCR contract; final category IDs must be agreed with backend."""
from datetime import date as Date
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class ReceiptExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")

    merchant: str | None = Field(default=None, description="Merchant printed on receipt; null if unreadable")
    total: Decimal | None = Field(default=None, ge=0, description="Grand total, not subtotal")
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    date: Date | None = None
    suggested_category: str | None = None
    # Uncalibrated LLM confidence must not be invented.
    confidence: float | None = Field(default=None, ge=0, le=1)


class ReceiptResult(BaseModel):
    extraction: ReceiptExtraction
    requires_review: bool = True
    warnings: list[str] = Field(default_factory=list)
