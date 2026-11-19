"""Authenticated receipt extraction; category values are controlled by the service."""
import hmac
import logging
from fastapi import APIRouter, Depends, File, Header, HTTPException, UploadFile

from app.core.config import Settings, get_settings
from app.models.receipt import ReceiptResult
from app.services.receipt_extractor import ReceiptProviderError, extract_receipt
from app.utils.images import InvalidReceiptImage, normalize_receipt_image

router = APIRouter(prefix="/v1/receipts", tags=["receipts"])
logger = logging.getLogger(__name__)


def require_service_auth(
    x_service_token: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> Settings:
    if not settings.service_api_key or settings.service_api_key == "replace-with-a-random-secret":
        raise HTTPException(status_code=503, detail="Service authentication is not configured")
    if not x_service_token or not hmac.compare_digest(x_service_token, settings.service_api_key):
        raise HTTPException(status_code=401, detail="Invalid service credentials")
    return settings


@router.post("/extract", response_model=ReceiptResult)
async def extract(
    image: UploadFile = File(...),
    settings: Settings = Depends(require_service_auth),
) -> ReceiptResult:
    """Only the uploaded receipt is user input. Categories come from trusted configuration."""
    try:
        try:
            categories = settings.allowed_categories()
        except ValueError as exc:
            logger.error("Receipt category catalog is not configured correctly")
            raise HTTPException(status_code=503, detail="Category catalog unavailable") from exc

        raw = await image.read(settings.max_upload_bytes + 1)
        normalized, mime = normalize_receipt_image(raw, settings.max_upload_bytes)
        return extract_receipt(normalized, mime, categories, settings)
    except InvalidReceiptImage as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ReceiptProviderError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        await image.close()
