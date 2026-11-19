# Pay-Lens — EasyPay Application

Pay-Lens and EasyPay are names for **the same app**. This repository includes a functioning Python API for local accounts, custom per-user categories, receipt OCR, review/validation, historical currency normalization, duplicate checks, and monthly spending reports. It does not yet include a mobile/web UI or live bank transfers.

## Run locally

Use Python 3.11+:

```powershell
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
# Set your real GEMINI_API_KEY in .env, which is never committed.
python -m uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000/docs. SQLite is initialized automatically at app startup. The local `paylense.db` is git-ignored.

## Complete receipt workflow

1. Register using `POST /v1/auth/register` (email and password at least 10 characters); save the returned bearer token.
2. Authenticate in Swagger with **Authorize** and the bearer token, or send `Authorization: Bearer <token>`.
3. View, create, rename, archive or restore your spending categories through `/v1/categories`.
4. Upload an image at `POST /v1/receipts/extract`. The server loads **that user's active categories**. No category JSON field is required.
5. The response is a saved `pending_review` draft with Gemini's extraction and warnings. It **never** contributes to reports yet.
6. Retrieve `GET /v1/receipts/{id}`; correct all extracted values and `POST /v1/receipts/{id}/confirm` with the following body:

```json
{
  "merchant": "Carrefour",
  "total": "850.00",
  "currency": "EGP",
  "date": "2026-11-01",
  "category_id": 1,
  "document_type": "receipt",
  "payment_confirmed": true
}
```

The `category_id` must belong to your account. Check the category listing first.

7. For suspected duplicate expenses, confirmation returns `pending_reconciliation`; repeat with `duplicate_resolution: "separate"` to record as distinct or `"same_existing"` to exclude the duplicate.
8. For foreign currency, historical indicative FX is looked up through [Frankfurter](https://frankfurter.dev/). If no verified rate is available the record becomes `pending_conversion`. Retry via `POST /v1/receipts/{id}/retry-conversion`.
9. View `GET /v1/reports/monthly?month=2026-11`. Only confirmed, normalized spending is included. It returns category totals in EGP and a count of excluded records.

Refunds, credit notes and quotations are recorded as **non-expense documents** and never inflate monthly spending. Invoices require explicit confirmation that they were paid. Rate source, historical rate date and original amounts are preserved.

## Rules and limitations

- Do not use Gemini's estimates for exchange rates, monthly totals or arithmetic.
- No receipt itemization: only merchant, total, currency, date, spending category and document type.
- Gemini output is always reviewed; uncertain fields remain null and uncalibrated confidence remains null.
- Uploaded images are normalized and discarded after extraction; only metadata and a hash are saved.
- A scanned receipt and a transaction originating from outside this repository cannot yet be automatically reconciled: future payment integration must check those IDs before counting spending.
- Local email/password accounts are currently supported. Production requires HTTPS, abuse/rate limits, account verification, password reset, secure operational backups, deployment review and end-to-end evaluation of Arabic/English receipt accuracy.
- Exchange-rate API values are **indicative**, not necessarily the bank's settled amount.
- The Python API handles the application data flow; frontend screens remain to be built.

Run tests: `python -m pytest -q`. Never put your Gemini key, database or actual receipt photos in Git.
