"""Receipt extraction schema. Model guesses cannot become financial facts without review."""
from datetime import date as Date
from decimal import Decimal
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

DocumentType = Literal["receipt", "invoice", "refund", "credit_note", "quotation", "unknown"]


class ReceiptExtraction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    merchant: str | None = None
    total: Decimal | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    date: Date | None = None
    suggested_category: str | None = None
    document_type: DocumentType = "unknown"
    confidence: float | None = Field(default=None, ge=0, le=1)


class ReceiptResult(BaseModel):
    extraction: ReceiptExtraction
    requires_review: bool = True
    warnings: list[str] = Field(default_factory=list)
