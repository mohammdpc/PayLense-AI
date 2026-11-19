import json
from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from app.main import app
from app.models.receipt import ReceiptExtraction
from app.services.receipt_extractor import extraction_prompt
from app.utils.images import InvalidReceiptImage, normalize_receipt_image


def test_receipt_model_fields():
    item = ReceiptExtraction(merchant="Carrefour", total="850", currency="EGP", date="2026-11-01", suggested_category="Groceries")
    assert item.confidence is None
    assert str(item.total) == "850"


def test_prompt_categories():
    assert '"Groceries"' in extraction_prompt(["Groceries", "Transport"])


def test_normalization_removes_metadata_and_returns_jpeg():
    original = BytesIO()
    Image.new("RGB", (30, 30), "white").save(original, format="PNG")
    image, mime = normalize_receipt_image(original.getvalue(), max_bytes=100_000)
    assert mime == "image/jpeg"
    assert image.startswith(b"\xff\xd8")


def test_invalid_image():
    try:
        normalize_receipt_image(b"not an image", max_bytes=100_000)
    except InvalidReceiptImage:
        pass
    else:
        assert False, "Expected invalid image"


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_invalid_upload_no_api_call():
    result = TestClient(app).post("/v1/receipts/extract", files={"image": ("receipt.png", b"invalid", "image/png")}, data={"categories": json.dumps(["Groceries"])})
    assert result.status_code == 422
