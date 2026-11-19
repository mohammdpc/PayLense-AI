"""Gemini receipt extraction adapter; independent of FastAPI and persistence."""
import json
import logging
from app.core.config import Settings
from app.models.receipt import ReceiptExtraction, ReceiptResult

logger = logging.getLogger(__name__)


class ReceiptProviderError(RuntimeError):
    pass


def extraction_prompt(categories: list[str]) -> str:
    options = json.dumps(categories, ensure_ascii=False)
    return (
        "Read this receipt (Arabic, English or mixed). Extract ONLY the grand total, "
        "merchant, receipt date, currency, and ONE suggested spending category. "
        "Output JSON matching the provided schema. Never invent missing or unreadable values: use null. "
        "Use ISO 8601 YYYY-MM-DD for unambiguous dates; use null for ambiguous dates. "
        "Currency must be a three-letter ISO code (EGP for Egyptian pounds) if known. "
        "Do not list individual items. Do not return confidence unless externally calibrated; set it to null. "
        "Allowed categories, choose EXACTLY one or null if no match: " + options
    )


def extract_receipt(image: bytes, mime_type: str, categories: list[str], settings: Settings) -> ReceiptResult:
    if not settings.gemini_api_key or settings.gemini_api_key == "replace-with-your-key":
        raise ReceiptProviderError("GEMINI_API_KEY must be configured locally")
    if not categories or len(categories) > 100 or any(not x.strip() for x in categories):
        raise ValueError("Provide 1–100 nonempty allowed categories from EasyPay")
    try:
        from google import genai
        from google.genai import types
        client = genai.Client(api_key=settings.gemini_api_key, http_options=types.HttpOptions(timeout=settings.gemini_timeout_ms))
        result = client.models.generate_content(
            model=settings.gemini_model,
            contents=[types.Part.from_bytes(data=image, mime_type=mime_type), extraction_prompt(categories)],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=ReceiptExtraction,
                temperature=0,
            ),
        )
        if not result.text:
            raise ReceiptProviderError("Model returned no structured extraction")
        parsed = ReceiptExtraction.model_validate_json(result.text)
        if parsed.suggested_category not in categories:
            parsed.suggested_category = None
        warnings = []
        for field in ("merchant", "total", "currency", "date", "suggested_category"):
            if getattr(parsed, field) is None:
                warnings.append(f"Missing or uncertain field: {field}")
        return ReceiptResult(extraction=parsed, warnings=warnings)
    except ReceiptProviderError:
        raise
    except Exception as exc:
        logger.warning("Receipt extraction provider failed: %s", type(exc).__name__)
        raise ReceiptProviderError("Receipt extraction is temporarily unavailable") from exc
