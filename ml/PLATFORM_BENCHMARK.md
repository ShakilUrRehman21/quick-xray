# Supported receipt upload benchmark

The 43 cases are fictional or reconstructed. No original customer screenshots were tested. Each file was posted to /upload using FastAPI TestClient and an isolated in-memory DuckDB ledger. The first attempt used no platform hint. A 422 triggers a manual retry, which does not earn automatic detection credit.

## Receipt-level checks

| Receipt type | Files | Auto | Exact items | Fees | Subtotal | Total | ID | Date | Review | All | Item F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Blinkit | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 100.0% |
| Zepto | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 13 | 100.0% |
| Instamart | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 100.0% |
| Swiggy Food | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 7 | 7 | 100.0% |
| Overall | 43 | 43 | 43 | 43 | 43 | 43 | 43 | 43 | 42 | 42 | 100.0% |

Instamart and Swiggy Food share the Swiggy backend label. They are grouped by the source layout. The API does not classify them separately.

Exact items require matching normalized product names, quantities and line totals, preserving duplicates. Name comparison ignores case, punctuation and spacing. Fees require all five charge and discount fields to match. Yearless receipts must preserve the correct month and day and request the year. A complete receipt passes every column. Suggestions receive no automatic extraction credit.

## Scope and limitations

The nine project fixtures include four text PDFs, two scanned PDFs and three images. The 24 stress tests use six synthetic variants per layout, including JPEG, PNG, WebP, reduced resolution, tilt, discounts, distance text and free delivery. Eight additional grocery cases test decimal prices and different quantities across two layouts. Two images re-render the transcribed Swiggy bills with new IDs and without personal details. The cases share templates and products. These results cannot estimate accuracy on real-world uploads.

The expected review set consists of six deliberate mismatches and two bills with missing years. Extra reviews count as differences even when OCR confidence warnings are reasonable.

Incorrect releases without review: 0.

## Exceptions

- Swiggy Food 7500342304 — review. OCR contains low-confidence text; verify against the original

## Reproduce

Run from the repository root on Windows with the backend environment, the bundled test receipts in fixtures and the local OCR packages installed.

    backend/.venv/Scripts/python.exe -m ml.evaluation.benchmark_platforms
    backend/.venv/Scripts/python.exe -m ml.evaluation.score_platforms
