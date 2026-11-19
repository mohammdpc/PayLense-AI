# PayLense AI — EasyPay AI Service

Minimal Python service for **receipt metadata extraction and expense category suggestions**. This is a prototype: no receipt itemization, financial transaction execution, persistence, or end-user authentication.

## Expected output

```json
{
  "extraction": {
    "merchant": "Carrefour",
    "total": 850,
    "currency": "EGP",
    "date": "2026-11-01",
    "suggested_category": "Groceries",
    "confidence": null
  },
  "requires_review": true,
  "warnings": []
}
```

`confidence` is intentionally null: an LLM's self-reported probability is not a calibrated reliability estimate. Users must review and confirm extracted values before storing expenses.

## Quick start (Python 3.11+)

```bash
python -m venv .venv
# Windows PowerShell: .venv\\Scripts\\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env    # On PowerShell: Copy-Item .env.example .env
# Add your Gemini API key to your LOCAL .env (never commit it).
uvicorn app.main:app --reload
pytest -q
```

API docs: http://127.0.0.1:8000/docs

Test without API key: `GET /health`. A real key is required for `/v1/receipts/extract`.

Example request:

```bash
curl -X POST http://127.0.0.1:8000/v1/receipts/extract \
  -F 'image=@sample-receipt.jpg' \
  -F 'categories=["Groceries","Transport","Bills","Shopping","Other"]'
```

## Architecture

- `app/api/`: HTTP boundary, basic input validation
- `app/core/`: configuration and secrets read from environment
- `app/models/`: strict Pydantic extraction contracts
- `app/services/`: Gemini adapter and prompt
- `app/utils/`: image validation, normalization, metadata removal
- `tests/`: isolated tests that do not invoke Gemini
- `docs/`: integration decisions and limitations

## Before production / backend integration

- Replace caller-provided categories with authenticated, backend-managed `Categories` records and IDs. **Never trust arbitrary categories submitted by an untrusted client.**
- Restrict endpoint access to authenticated backend services (no public upload endpoint).
- Confirm consent/privacy terms before sending financial documents to a hosted provider; use synthetic/redacted receipts during development.
- Add rate limiting, cost controls, request IDs and metrics, and secure short-term handling of uploads.
- Prevent duplicate expense counting when a receipt corresponds to a payment already recorded in EasyPay.
- Resolve uncertain amount/date/currency and enforce user confirmation before committing any expense.
- Change `GEMINI_MODEL` if your account has access to a different supported model; model availability and quotas change.
- Evaluate accuracy on Arabic, English, and bilingual receipts; compare against dedicated OCR providers.
