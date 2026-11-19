"""Prototype endpoint; replace category list with backend-sourced catalog before integration."""
from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from app.core.config import get_settings
from app.models.receipt import ReceiptResult
from app.services.receipt_extractor import ReceiptProviderError, extract_receipt
from app.utils.images import InvalidReceiptImage, normalize_receipt_image

router = APIRouter(prefix="/v1/receipts", tags=["receipts"])


@router.post("/extract", response_model=ReceiptResult)
async def extract(image: UploadFile = File(...), categories: str = Form(...)) -> ReceiptResult:
    """categories: JSON array of strings. Endpoint must be protected by the main backend in production."""
    import json
    try:
        choices = json.loads(categories)
        if not isinstance(choices, list) or not all(isinstance(c, str) for c in choices):
            raise ValueError("Invalid categories")
        config = get_settings()
        raw = await image.read(config.max_upload_bytes + 1)
        normalized, mime = normalize_receipt_image(raw, config.max_upload_bytes)
        return extract_receipt(normalized, mime, choices, config)
    except (ValueError, InvalidReceiptImage) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ReceiptProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        await image.close()
