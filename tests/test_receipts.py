import json
from io import BytesIO
from PIL import Image
from fastapi.testclient import TestClient
from app.core.config import Settings, get_settings
from app.main import app
from app.models.receipt import ReceiptExtraction, ReceiptResult
from app.services.receipt_extractor import extraction_prompt
from app.utils.images import InvalidReceiptImage, normalize_receipt_image


def make_settings(**overrides):
    values = dict(service_api_key="test-service-secret", categories_json='["Groceries","Shopping"]')
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_receipt_model_fields():
    receipt = ReceiptExtraction(merchant="Carrefour", total="850", currency="EGP", date="2026-11-01", suggested_category="Groceries")
    assert receipt.confidence is None
    assert str(receipt.total) == "850"


def test_prompt_categories():
    assert '"Groceries"' in extraction_prompt(["Groceries", "Shopping"])


def test_image_normalization():
    original = BytesIO()
    Image.new("RGB", (30, 30), "white").save(original, format="PNG")
    data, mime = normalize_receipt_image(original.getvalue(), 100_000)
    assert mime == "image/jpeg"
    assert data.startswith(b"\xff\xd8")


def test_invalid_image():
    try:
        normalize_receipt_image(b"not an image", 100_000)
    except InvalidReceiptImage:
        return
    raise AssertionError("Expected invalid image")


def test_health():
    assert TestClient(app).get("/health").json() == {"status": "ok"}


def test_category_config_rejects_bad_json():
    for value in ("grocieres", "[]", '["Groceries","Groceries"]', '{"id": 1}'):
        try:
            make_settings(categories_json=value).allowed_categories()
        except ValueError:
            continue
        raise AssertionError(f"Invalid catalog unexpectedly accepted: {value}")


def test_requires_auth():
    app.dependency_overrides[get_settings] = lambda: make_settings()
    try:
        response = TestClient(app).post("/v1/receipts/extract")
        assert response.status_code == 401
    finally:
        app.dependency_overrides.clear()


def test_invalid_upload_no_provider_call():
    app.dependency_overrides[get_settings] = lambda: make_settings()
    try:
        response = TestClient(app).post(
            "/v1/receipts/extract",
            headers={"X-Service-Token": "test-service-secret"},
            files={"image": ("receipt.png", b"invalid", "image/png")},
        )
        assert response.status_code == 422
    finally:
        app.dependency_overrides.clear()


def test_valid_upload_uses_server_categories(monkeypatch):
    captured = {}

    def fake_extract(image, mime, categories, settings):
        captured["categories"] = categories
        return ReceiptResult(extraction=ReceiptExtraction(
            merchant="METRO", total="373.99", currency="EGP", date="2021-09-17",
            suggested_category="Groceries", confidence=None,
        ))

    monkeypatch.setattr("app.api.receipts.extract_receipt", fake_extract)
    pic = BytesIO()
    Image.new("RGB", (30, 30), "white").save(pic, format="JPEG")
    app.dependency_overrides[get_settings] = lambda: make_settings()
    try:
        response = TestClient(app).post(
            "/v1/receipts/extract",
            headers={"X-Service-Token": "test-service-secret"},
            files={"image": ("receipt.jpg", pic.getvalue(), "image/jpeg")},
        )
        assert response.status_code == 200, response.text
        assert captured["categories"] == ["Groceries", "Shopping"]
        assert response.json()["extraction"]["suggested_category"] == "Groceries"
        assert response.json()["requires_review"] is True
    finally:
        app.dependency_overrides.clear()
