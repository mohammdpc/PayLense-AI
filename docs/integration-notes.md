# AI receipt integration contract

## Agreed responsibility boundary

The AI extracts merchant, total, currency, date, and category suggestion; no item-level extraction. Confidence stays null until an independent calibrated scoring method exists. The EasyPay backend must authenticate end users, own authoritative Categories IDs, confirm/correct extracted values, detect double-counted transactions, reconcile credit notes/refunds, persist confirmed receipts, and calculate monthly aggregates using deterministic code.

## API

`POST /v1/receipts/extract`: multipart image upload; server-to-server `X-Service-Token`; categories are read from trusted service configuration rather than user input. Server config requires `SERVICE_API_KEY` and `CATEGORIES_JSON`. On future integration, the catalog loader can read from the authenticated EasyPay backend, retaining the same extraction contract.

Status codes: 401 invalid/missing service token; 422 invalid image; 503 configuration/provider unavailable. All outputs require human review, even when fields appear complete. The service must not be exposed directly to mobile/web clients.

## Data quality and deployment requirements

- Never invent missing fields; return null.
- Only allow names from the server-managed category catalog.
- Do not assign an unmeasured probability as model confidence.
- Avoid saving or logging sensitive receipt contents.
- Evaluate Arabic, English, and mixed receipts for amount/date/currency correctness.
- Distinguish receipts from refunds and credit notes before monthly aggregation.
- Add deployment-level TLS, rate limiting, monitoring and restricted networking.
- In the backend integration, replace static category configuration with a trusted catalog source and confirm that category names map to IDs.
