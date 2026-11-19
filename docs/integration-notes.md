# Integration and evaluation notes

## Agreed scope

Receipt extraction returns merchant, total, currency, date, suggested category, and confidence (null until calibrated). Item-level extraction is out of scope. Monthly category aggregates and totals are computed by backend SQL/application code, not LLMs.

## Ownership

AI service extracts and proposes metadata only. Backend owns user authentication, the official category catalogue, recording corrected/confirmed expenses, transaction reconciliation, and monthly analytics. No AI-initiated transfers.

## Data quality and safety

- Confirmation screen always required; do not trust extracted fields automatically.
- Require valid ISO date, valid ISO currency and nonnegative amount, nulls for unknowns.
- The provided category must exist in the backend's allowed category catalogue.
- Detect potential duplicate between scanned receipt and existing EasyPay payment (backend responsibility).
- Do not claim confidence 0.94 from an uncalibrated LLM. Use null until a measured confidence estimator exists.
- Avoid sending personal financial data through consumer/free hosted API plans without evaluating provider data usage terms and consent.

## Evaluation plan

Evaluate 30–50 consenting/redacted/synthetic Egyptian receipts: Arabic only, English only, bilingual, distorted/faded, and unusual layouts. Measure exact total accuracy, currency/date extraction, merchant recognition, category accuracy, median/p95 latency and cost. Log errors without logging images or sensitive content.

## API design status

`POST /v1/receipts/extract` is a prototype accepting a file and a JSON array of category names; this is **not** the final authenticated service contract. Coordinate with backend to provide trusted category IDs and persist only reviewed outputs.
