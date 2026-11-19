"""User isolation, duplicate prevention, and document-type accounting tests."""
import hashlib
from datetime import date
from fastapi.testclient import TestClient
from app.core.config import get_settings
from app.core.database import db
from app.main import app


def register(client, email):
    result = client.post("/v1/auth/register", json={"email": email, "password": "a-strong-test-password"})
    assert result.status_code == 201, result.text
    return {"Authorization": f"Bearer {result.json()['access_token']}"}


def test_isolation_and_duplicate_handling(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "isolation.db"))
    get_settings.cache_clear()
    with TestClient(app) as client:
        first = register(client, "first@example.com")
        second = register(client, "second@example.com")
        mine = client.get("/v1/categories", headers=first).json()
        theirs = client.get("/v1/categories", headers=second).json()
        own_id = mine[0]["id"]
        assert client.patch(f"/v1/categories/{own_id}", headers=second, json={"name": "Hacked"}).status_code == 404
        assert client.get("/v1/categories", headers=second).json() == theirs
        with db() as conn:
            user_id = conn.execute("SELECT id FROM users WHERE email=?", ("first@example.com",)).fetchone()[0]
            conn.execute(
                """INSERT INTO receipts(user_id,image_hash,review_status)
                   VALUES(?,?,'pending_review'),(?,?,'pending_review')""",
                (user_id, "same-image", user_id, "same-image"),
            )
            rows = conn.execute("SELECT id FROM receipts WHERE user_id=? ORDER BY id", (user_id,)).fetchall()
        payload = {
            "merchant": "METRO", "total": "300.00", "currency": "EGP",
            "date": "2021-09-17", "category_id": own_id,
            "document_type": "receipt", "payment_confirmed": True,
        }
        response = client.post(f"/v1/receipts/{rows[0]['id']}/confirm", headers=first, json=payload)
        assert response.status_code == 200, response.text
        response = client.post(f"/v1/receipts/{rows[1]['id']}/confirm", headers=first, json=payload)
        assert response.json()["status"] == "pending_reconciliation"
        response = client.post(f"/v1/receipts/{rows[1]['id']}/confirm", headers=first,
                               json={**payload, "duplicate_resolution": "same_existing"})
        assert response.json()["status"] == "linked_duplicate"
        report = client.get("/v1/reports/monthly?month=2021-09", headers=first).json()
        assert report["total_spent"] == "300.00"
        assert client.get(f"/v1/receipts/{rows[0]['id']}", headers=second).status_code == 404
    get_settings.cache_clear()


def test_refund_does_not_inflate_expenses(tmp_path, monkeypatch):
    monkeypatch.setenv("SQLITE_PATH", str(tmp_path / "refund.db"))
    get_settings.cache_clear()
    with TestClient(app) as client:
        user = register(client, "refund@example.com")
        category_id = client.get("/v1/categories", headers=user).json()[0]["id"]
        with db() as conn:
            uid = conn.execute("SELECT id FROM users LIMIT 1").fetchone()[0]
            receipt = conn.execute("INSERT INTO receipts(user_id,image_hash) VALUES(?,?)",
                                   (uid, "refund-image")).lastrowid
        result = client.post(f"/v1/receipts/{receipt}/confirm", headers=user, json={
            "merchant": "Shop", "total": "100.00", "currency": "EGP",
            "date": "2021-09-17", "category_id": category_id,
            "document_type": "credit_note", "payment_confirmed": False,
        })
        assert result.status_code == 200, result.text
        assert result.json()["status"] == "confirmed_non_expense"
        assert client.get("/v1/reports/monthly?month=2021-09", headers=user).json()["total_spent"] == "0.00"
    get_settings.cache_clear()
