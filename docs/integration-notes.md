# Receipt and reporting policies

Pay-Lens = EasyPay (one application).

## User-specific categories
Every account starts with default categories copied into its own catalog. User categories can be added, renamed, archived or restored. Archived categories remain in existing historical reports. Extraction gets only the authenticated user's active category names; no arbitrary category list is accepted from the request.

## Receipt lifecycle
Receipt image -> Gemini field extraction -> warnings and saved pending_review draft -> user corrects/confirms all fields -> duplicate check -> historical FX if needed -> confirmed reportable expense, or pending_conversion/pending_reconciliation/confirmed_non_expense. Only status confirmed with a non-null reporting_amount is included in monthly reports. No Gemini-generated accounting or fabricated confidence.

## Currency and returns
Currency is kept in its original ISO-style code and amount. For foreign receipts, retrieve a historical EGP rate dated at or before receipt date (no older than 7 days) from Frankfurter. Persist rate, effective date and source. If unavailable, leave out of reports pending retry. Reference rates are estimates; card settlement may differ. Refunds, credit notes and quotations are not expenses, and invoices require payment confirmation.

## Integrity and limitations
The document image is untrusted data, not a source of instructions. Generated content must match strict Pydantic schema; user review remains mandatory. Duplicates detected by normalized image hash or a merchant/date/amount/currency fingerprint require an explicit resolution. The application does not currently import external financial transactions, so cross-system duplicate checks will require their integration.

SQLite is appropriate for a single-instance local deployment, not a multi-node financial production service without additional architecture work. Harden authentication/rate limits, backups, deployment networking, data retention/privacy, field validation, and historical FX coverage before real-user production rollout.
