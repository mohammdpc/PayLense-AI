# PayLense AI — EasyPay AI Service

Receipt image understanding and category suggestions for the EasyPay application. This is the actual AI service, developed and tested incrementally. It does **not** initiate transactions or save expenses. The EasyPay backend owns authentication of end users, category IDs, receipt confirmation, duplicate detection, persistence, and monthly report calculations.

## Setup (Python 3.11+)

```powershell
python -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
# Edit .env: set GEMINI_API_KEY, SERVICE_API_KEY, and CATEGORIES_JSON.
python -m uvicorn app.main:app --reload
python -m pytest -q
```

API documentation: http://127.0.0.1:8000/docs

## Receipt extraction API

`POST /v1/receipts/extract` accepts only **multipart/form-data** with the `image` file. The trusted EasyPay backend must send the `X-Service-Token` header matching `SERVICE_API_KEY`. Set a long random token in your local `.env`, which is ignored by Git. **Do not ship this service token to browsers or mobile apps.** The AI service must be network-restricted to the backend in deployment, use TLS, and apply gateway rate limiting.

For local Swagger testing, click **Authorize** if available or supply `X-Service-Token` in the endpoint's header field, upload the image, and Execute. There is **no categories form field** anymore.

Example PowerShell call:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/v1/receipts/extract" -H "X-Service-Token: YOUR_LOCAL_SERVICE_TOKEN" -F "image=@C:\path\receipt.jpg"
```

The category names are read from the server-controlled `CATEGORIES_JSON` setting. For now copy the exact approved values from EasyPay's database `Categories` table; before backend deployment, replace the static configuration source with an authenticated backend category-catalog adapter, preserving this API contract. Invalid/missing catalog configuration fails closed (503).

Example response (illustrative):

```json
{
  "extraction": {
    "merchant": "METRO",
    "total": 373.99,
    "currency": "EGP",
    "date": "2021-09-17",
    "suggested_category": "Groceries",
    "confidence": null
  },
  "requires_review": true,
  "warnings": []
}
```

Unknown data should be null; the LLM is not permitted to invent confidence scores. The user **must review extracted information** before EasyPay records spending. For refunds or credit notes, the backend must identify and reconcile the document type before including it in monthly spending reports.

## Project boundaries

- `app/api/`: authenticated HTTP upload boundary and input validation
- `app/core/`: server configuration and secrets
- `app/models/`: strict extraction contracts
- `app/services/`: Gemini integration, prompt and structured parsing
- `app/utils/`: image validation and normalization
- `tests/`: automated unit and HTTP contract tests (no real Gemini requests)
- `docs/`: integration and evaluation constraints

## Operational requirements

Protect the service using private networking, TLS, centrally managed secrets and API-gateway rate limits. Do not log receipt contents or service tokens. Explicitly review data-processing terms and obtain appropriate consent before transmitting financial documents to hosted providers. Evaluate extraction on a multilingual, representative receipt dataset before claiming production accuracy. A live Gemini call requires a valid API key and a model available to your account.
