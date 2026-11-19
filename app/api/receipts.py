"""One-app receipt lifecycle: extraction -> review -> normalization -> confirmed analytics."""
import hashlib
import json
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.api.auth import current_user
from app.core.config import get_settings
from app.core.database import db, user_categories
from app.models.receipt import DocumentType
from app.services.forex import ExchangeRateUnavailable, historical_egp_rate
from app.services.receipt_extractor import ReceiptProviderError, extract_receipt
from app.utils.images import InvalidReceiptImage, normalize_receipt_image

router = APIRouter(prefix="/v1/receipts", tags=["receipts"])


def public_receipt(row):
    data = dict(row)
    data.pop("user_id", None)
    data.pop("image_hash", None)
    data["warnings"] = json.loads(data.pop("warnings_json", "[]"))
    return data


def owned_receipt(connection, user_id: int, receipt_id: int):
    row = connection.execute(
        "SELECT * FROM receipts WHERE user_id=? AND id=?", (user_id, receipt_id)
    ).fetchone()
    if row is None:
        raise HTTPException(404, "Receipt not found")
    return row


def money(amount: Decimal) -> str:
    return str(amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


class Confirmation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    merchant: str = Field(min_length=1, max_length=200)
    total: Decimal = Field(gt=0, max_digits=16, decimal_places=2)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    date: date
    category_id: int = Field(gt=0)
    document_type: DocumentType
    payment_confirmed: bool = False
    duplicate_resolution: Literal["separate", "same_existing"] | None = None

    @field_validator("merchant")
    @classmethod
    def nonempty_merchant(cls, value):
        if not value.strip():
            raise ValueError("Merchant is required")
        return value.strip()


@router.post("/extract")
async def extract(image: UploadFile = File(...), user_id: int = Depends(current_user)):
    """Create a reviewable draft. No extracted amount is automatically reported."""
    try:
        settings = get_settings()
        with db() as connection:
            categories = user_categories(connection, user_id)
        if not categories:
            raise HTTPException(409, "Create or restore a category before scanning")
        raw = await image.read(settings.max_upload_bytes + 1)
        normalized, mime = normalize_receipt_image(raw, settings.max_upload_bytes)
        digest = hashlib.sha256(normalized).hexdigest()
        try:
            result = extract_receipt(normalized, mime, [c["name"] for c in categories], settings)
        except ReceiptProviderError as exc:
            raise HTTPException(503, str(exc)) from exc
        data = result.extraction
        proposed = next((c["id"] for c in categories if c["name"] == data.suggested_category), None)
        warnings = list(result.warnings)
        if data.currency and data.currency != settings.reporting_currency:
            warnings.append("Foreign currency: historical conversion is required before reporting")
        if data.date and data.date > date.today():
            warnings.append("Receipt date is in the future")
        if data.document_type in ("refund", "credit_note", "quotation", "invoice", "unknown"):
            warnings.append("Document type requires payment/expense verification")
        with db() as connection:
            existing = connection.execute(
                "SELECT id FROM receipts WHERE user_id=? AND image_hash=? ORDER BY id DESC LIMIT 1",
                (user_id, digest),
            ).fetchone()
            if existing:
                warnings.append("Potential duplicate of receipt #" + str(existing["id"]))
            cursor = connection.execute(
                """INSERT INTO receipts
                (user_id, image_hash, merchant, total, currency, receipt_date, category_id,
                 document_type, warnings_json) VALUES(?,?,?,?,?,?,?,?,?)""",
                (user_id, digest, data.merchant, str(data.total) if data.total is not None else None,
                 data.currency, data.date.isoformat() if data.date else None,
                 proposed, data.document_type, json.dumps(warnings)),
            )
            receipt_id = cursor.lastrowid
        return {
            "id": receipt_id, "status": "pending_review", "extraction": result.extraction,
            "suggested_category_id": proposed, "requires_review": True, "warnings": warnings,
        }
    except InvalidReceiptImage as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        await image.close()


@router.get("")
def list_receipts(user_id: int = Depends(current_user)):
    with db() as connection:
        rows = connection.execute(
            "SELECT * FROM receipts WHERE user_id=? ORDER BY id DESC LIMIT 100", (user_id,)
        ).fetchall()
    return [public_receipt(row) for row in rows]


@router.get("/{receipt_id}")
def get_receipt(receipt_id: int, user_id: int = Depends(current_user)):
    with db() as connection:
        return public_receipt(owned_receipt(connection, user_id, receipt_id))


@router.post("/{receipt_id}/confirm")
def confirm_receipt(receipt_id: int, form: Confirmation, user_id: int = Depends(current_user)):
    """Explicit review of all fields. Prevent duplicate and non-expense contamination."""
    with db() as connection:
        row = owned_receipt(connection, user_id, receipt_id)
        if row["review_status"] not in ("pending_review", "pending_conversion", "pending_reconciliation"):
            raise HTTPException(409, "Receipt is not awaiting confirmation")
        category = connection.execute(
            "SELECT id FROM categories WHERE id=? AND user_id=? AND active=1",
            (form.category_id, user_id),
        ).fetchone()
        if category is None:
            raise HTTPException(422, "Invalid or inactive category")
        if form.date > date.today():
            raise HTTPException(422, "Future receipt dates are not accepted")
        if form.document_type == "unknown":
            raise HTTPException(422, "Select the document type before confirming")

        duplicate = connection.execute(
            """SELECT id FROM receipts WHERE user_id=? AND id<>?
               AND review_status IN ('confirmed','confirmed_non_expense')
               AND (image_hash=? OR
                 (receipt_date=? AND lower(merchant)=lower(?) AND total=? AND currency=?))
               LIMIT 1""",
            (user_id, receipt_id, row["image_hash"], form.date.isoformat(),
             form.merchant, money(form.total), form.currency),
        ).fetchone()
        if duplicate and form.duplicate_resolution is None:
            connection.execute(
                "UPDATE receipts SET review_status='pending_reconciliation' WHERE id=?",
                (receipt_id,),
            )
            return {"id": receipt_id, "status": "pending_reconciliation",
                    "possible_duplicate_id": duplicate["id"], "requires_review": True}

        original = money(form.total)
        fields = (form.merchant, original, form.currency, form.date.isoformat(),
                  form.category_id, form.document_type)

        if duplicate and form.duplicate_resolution == "same_existing":
            connection.execute(
                """UPDATE receipts SET merchant=?,total=?,currency=?,receipt_date=?,
                category_id=?,document_type=?,review_status='linked_duplicate',
                reporting_amount=NULL,confirmed_at=CURRENT_TIMESTAMP WHERE id=?""",
                (*fields, receipt_id),
            )
            return {"id": receipt_id, "status": "linked_duplicate", "reporting_amount": None}

        if form.document_type in ("quotation", "refund", "credit_note") or not form.payment_confirmed:
            status = "confirmed_non_expense" if form.document_type in ("quotation", "refund", "credit_note") else "pending_review"
            if status == "pending_review":
                raise HTTPException(422, "Confirm that payment occurred before including it in spending")
            connection.execute(
                """UPDATE receipts SET merchant=?,total=?,currency=?,receipt_date=?,
                category_id=?,document_type=?,review_status=?,reporting_amount=NULL,
                confirmed_at=CURRENT_TIMESTAMP WHERE id=?""",
                (*fields, status, receipt_id),
            )
            return {"id": receipt_id, "status": status, "reporting_amount": None}

        normalized, rate, rate_date, source = None, None, None, None
        status = "confirmed"
        if form.currency == "EGP":
            normalized = original
        else:
            try:
                fx = historical_egp_rate(form.currency, form.date)
                rate, rate_date, source = fx["rate"], fx["date"], fx["source"]
                normalized = money(form.total * Decimal(rate))
            except ExchangeRateUnavailable:
                status = "pending_conversion"

        connection.execute(
            """UPDATE receipts SET merchant=?,total=?,currency=?,receipt_date=?,
            category_id=?,document_type=?,review_status=?,reporting_amount=?,
            exchange_rate=?,exchange_rate_date=?,exchange_rate_source=?,
            confirmed_at=CURRENT_TIMESTAMP WHERE id=?""",
            (*fields, status, normalized, rate, rate_date, source, receipt_id),
        )
        return {
            "id": receipt_id, "status": status, "original_amount": original,
            "original_currency": form.currency, "reporting_amount": normalized,
            "reporting_currency": "EGP", "exchange_rate": rate,
            "exchange_rate_date": rate_date, "exchange_rate_source": source,
        }


@router.post("/{receipt_id}/retry-conversion")
def retry_conversion(receipt_id: int, user_id: int = Depends(current_user)):
    with db() as connection:
        row = owned_receipt(connection, user_id, receipt_id)
        if row["review_status"] != "pending_conversion":
            raise HTTPException(409, "Receipt is not awaiting conversion")
        try:
            fx = historical_egp_rate(row["currency"], date.fromisoformat(row["receipt_date"]))
        except ExchangeRateUnavailable as exc:
            raise HTTPException(503, str(exc)) from exc
        # Recheck duplicates: another pending foreign receipt may have been confirmed
        # while this one was waiting for exchange rates.
        duplicate = connection.execute(
            """SELECT id FROM receipts WHERE user_id=? AND id<>?
               AND review_status='confirmed'
               AND (image_hash=? OR
                 (receipt_date=? AND lower(merchant)=lower(?) AND total=? AND currency=?))
               LIMIT 1""",
            (user_id, receipt_id, row["image_hash"], row["receipt_date"],
             row["merchant"], row["total"], row["currency"]),
        ).fetchone()
        if duplicate:
            connection.execute(
                "UPDATE receipts SET review_status='pending_reconciliation' WHERE id=?",
                (receipt_id,),
            )
            return {"id": receipt_id, "status": "pending_reconciliation",
                    "possible_duplicate_id": duplicate["id"], "requires_review": True}
        amount = money(Decimal(row["total"]) * Decimal(fx["rate"]))
        connection.execute(
            """UPDATE receipts SET review_status='confirmed',reporting_amount=?,
            exchange_rate=?,exchange_rate_date=?,exchange_rate_source=? WHERE id=?""",
            (amount, fx["rate"], fx["date"], fx["source"], receipt_id),
        )
    return {"id": receipt_id, "status": "confirmed", "reporting_amount": amount,
            "reporting_currency": "EGP", "exchange_rate": fx["rate"],
            "exchange_rate_date": fx["date"], "exchange_rate_source": fx["source"]}
