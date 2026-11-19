# PayLense AI — AI receipt extraction service for EasyPay

The repository owns **AI functionality only**: image normalization, Gemini extraction, category suggestions, warnings, and an authenticated integration API. EasyPay owns users, category CRUD and storage, corrections/approval, expense records, conversion and financial reporting. Both components are features of the same EasyPay application, not separate consumer apps.

## Setup

```powershell
python -m pip install -r requirements-dev.txt
# Keep your existing .env, but remove CATEGORIES_JSON and rotate any disclosed secrets.
python -m uvicorn app.main:app --reload
python -m pytest -q
```

Swagger: http://127.0.0.1:8000/docs

## Trusted backend category contract

`POST /v1/receipts/extract` uses `multipart/form-data`:

- `image`: JPEG, PNG or WebP receipt image.
- `categories`: JSON array of `{"id": integer, "name": string}` entries taken from the **authenticated user's authorized active categories in EasyPay**.
- `X-Service-Token`: secret shared by the EasyPay backend and this private AI service.

The backend must determine user identity and allowed categories; never forward arbitrary category JSON submitted by the mobile/web user. Keep this service on a private network, with TLS and gateway rate limiting. A shared service token authenticates the calling backend but does **not** identify end users.

Example with a local test image:

```powershell
curl.exe -X POST "http://127.0.0.1:8000/v1/receipts/extract" `
  -H "X-Service-Token: YOUR_NEW_SERVICE_TOKEN" `
  -F "image=@C:\path\receipt.jpg" `
  -F 'categories=[{"id":1,"name":"Groceries"},{"id":12,"name":"University"},{"id":14,"name":"Subscriptions"}]'
```

Example response (illustrative only):

```json
{
  "extraction": {
    "merchant": "METRO",
    "total": 373.99,
    "currency": "EGP",
    "date": "2021-09-17",
    "suggested_category": "Groceries",
    "document_type": "receipt",
    "confidence": null
  },
  "suggested_category_id": 1,
  "requires_review": true,
  "warnings": []
}
```

## Responsibility boundaries

Gemini does not convert foreign currency, execute transactions, save expenses, calculate reports or assign uncalibrated confidence scores. AI validation warns about missing fields, foreign currencies, future dates and non-expense documents. The EasyPay backend must check duplicates against its ledger, verify historical FX rates, reconcile card settlements, obtain user confirmation and exclude unresolved records from monthly aggregates.

The category provider is an adapter: `CategoryProvider` and `BackendProvidedCategoryProvider` process authorized per-request categories, while `InMemoryCategoryProvider` supports isolated tests. The service holds no category database and the Gemini prompt cannot invent category IDs.

Do not upload real financial documents to a third-party API without appropriate consent and a suitable data-processing arrangement.
