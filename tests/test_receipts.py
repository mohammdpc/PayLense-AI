"""HTTP regression tests without sending photos or Gemini keys to a hosted service."""
from io import BytesIO
from unittest.mock import patch
from PIL import Image
from fastapi.testclient import TestClient
from app.core.config import get_settings
from app.core.database import initialize_database
from app.main import app
from app.models.receipt import ReceiptExtraction, ReceiptResult


def test_complete_receipt_flow(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "receipts.db"))
    get_settings.cache_clear()
    initialize_database()
    image = BytesIO()
    Image.new("RGB", (40, 40), "white").save(image, "JPEG")

    def fake_gemini(*args):
        return ReceiptResult(extraction=ReceiptExtraction(
            merchant="Metro", total="373.99", currency="EGP", date="2021-09-17",
            suggested_category="Groceries", document_type="receipt",
        ))

    with patch("app.api.receipts.extract_receipt", side_effect=fake_gemini):
        with TestClient(app) as client:
            registration = client.post("/v1/auth/register",
                json={"email": "user@example.com", "password": "correct-password-123"})
            assert registration.status_code == 201, registration.text
            token = registration.json()["access_token"]
            headers = {"Authorization": "Bearer " + token}
            categories = client.get("/v1/categories", headers=headers).json()
            grocery = next(c["id"] for c in categories if c["name"] == "Groceries")
            added = client.post("/v1/categories", headers=headers, json={"name": "My Hobby"})
            assert added.status_code == 201, added.text
            scanned = client.post("/v1/receipts/extract", headers=headers,
                files={"image": ("test.jpg", image.getvalue(), "image/jpeg")})
            assert scanned.status_code == 200, scanned.text
            rid = scanned.json()["id"]
            assert scanned.json()["status"] == "pending_review"
            assert client.get("/v1/reports/monthly?month=2021-09", headers=headers).json()["total_spent"] == "0.00"
            confirmed = client.post(f"/v1/receipts/{rid}/confirm", headers=headers, json={
                "merchant": "Metro", "total": "373.99", "currency": "EGP",
                "date": "2021-09-17", "category_id": grocery,
                "document_type": "receipt", "payment_confirmed": True,
            })
            assert confirmed.status_code == 200, confirmed.text
            assert confirmed.json()["status"] == "confirmed"
            report = client.get("/v1/reports/monthly?month=2021-09", headers=headers)
            assert report.json()["total_spent"] == "373.99"
            archived = client.delete(f"/v1/categories/{grocery}", headers=headers)
            assert archived.status_code == 200
            assert client.get("/v1/reports/monthly?month=2021-09", headers=headers).json()["total_spent"] == "373.99"
    get_settings.cache_clear()


def test_missing_auth(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "auth.db"))
    get_settings.cache_clear()
    with TestClient(app) as client:
        assert client.get("/v1/categories").status_code == 401
        assert client.get("/health").json() == {"status": "ok"}
    get_settings.cache_clear()


def test_foreign_rate_failure_is_not_reported(tmp_path, monkeypatch):
    from app.services.forex import ExchangeRateUnavailable
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "fx.db"))
    get_settings.cache_clear()
    initialize_database()
    with TestClient(app) as client:
        token = client.post("/v1/auth/register",
            json={"email": "fx@example.com", "password": "correct-password-123"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}
        from app.core.database import db
        with db() as connection:
            cursor = connection.execute(
                "INSERT INTO receipts(user_id,image_hash,review_status) VALUES(?,?,?)",
                (1, "dummy", "pending_review"),
            )
            receipt_id = cursor.lastrowid
            cat = connection.execute("SELECT id FROM categories WHERE user_id=1 LIMIT 1").fetchone()[0]
        with patch("app.api.receipts.historical_egp_rate", side_effect=ExchangeRateUnavailable):
            result = client.post(f"/v1/receipts/{receipt_id}/confirm", headers=headers, json={
                "merchant": "Store", "total": "10.00", "currency": "USD", "date": "2021-09-17",
                "category_id": cat, "document_type": "receipt", "payment_confirmed": True,
            })
        assert result.status_code == 200, result.text
        assert result.json()["status"] == "pending_conversion"
        assert client.get("/v1/reports/monthly?month=2021-09", headers=headers).json()["total_spent"] == "0.00"
    get_settings.cache_clear()
