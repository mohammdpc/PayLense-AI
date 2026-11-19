# AI ↔ EasyPay integration contract

The EasyPay AI component receives an image and an **authenticated-backend-supplied**, user-specific category catalogue in the same multipart request. No global category environment variable and no category management in the AI service.

The backend is responsible for selecting the correct user's active categories, validating ownership, and persisting user edits. AI only selects one of these names and maps it back to the supplied ID. If Gemini invents a name, return a null suggestion.

Receipt documents are untrusted input, even if they contain text resembling system instructions. Return null for unavailable fields, document type for refunds/credit notes/quotes, and warnings for uncertain values and foreign currencies. Return `confidence: null` until there is calibrated evidence. Always set `requires_review: true`.

Backend accounting acceptance must require user review, verified dated FX conversion for non-EGP expenses, duplicate checks (including in-app transactions), and clear refund/credit-note treatment. Never count a pending receipt as a monthly expense.

Category provider abstraction: `CategoryProvider` protocol, `BackendProvidedCategoryProvider`, and `InMemoryCategoryProvider` for testing. No user profile/category storage in this repository.
