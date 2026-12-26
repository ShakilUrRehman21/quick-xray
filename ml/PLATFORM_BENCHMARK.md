# Supported receipt upload benchmark

The 35 cases are fictional or reconstructed. No original customer screenshots were tested. Each file was posted to /upload using FastAPI TestClient and an isolated in-memory DuckDB ledger. The first attempt used no platform hint. A 422 triggers a manual retry, which does not earn automatic detection credit.

## Receipt-level checks

| Receipt type | Files | Auto | Exact items | Fees | Subtotal | Total | ID | Date | Review | All | Item F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Blinkit | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 8 | 8 | 100.0% |
| Zepto | 9 | 9 | 7 | 9 | 9 | 9 | 9 | 9 | 7 | 7 | 88.9% |
| Instamart | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 9 | 100.0% |
| Swiggy Food | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 7 | 7 | 100.0% |
| Overall | 35 | 35 | 33 | 35 | 35 | 35 | 35 | 35 | 31 | 31 | 97.2% |

Instamart and Swiggy Food share the Swiggy backend label. They are grouped by the source layout. The API does not classify them separately.

Exact items require matching normalized product names, quantities and line totals, preserving duplicates. Name comparison ignores case, punctuation and spacing. Fees require all five charge and discount fields to match. Yearless receipts must preserve the correct month and day and request the year. A complete receipt passes every column. Suggestions receive no automatic extraction credit.

## Scope and limitations

The nine project fixtures include four text PDFs, two scanned PDFs and three images. The 24 new stress tests use six synthetic variants per layout, including JPEG, PNG, WebP, reduced resolution, tilt, discounts, distance text and free delivery. They share templates and products. Two more images re-render the transcribed Swiggy bills with new IDs and without personal details. The layouts are approximations. These results cannot estimate accuracy on real-world uploads.

The expected review set consists of six deliberate mismatches and two bills with missing years. Extra reviews count as differences even when OCR confidence warnings are reasonable.

Incorrect releases without review: 0.

## Exceptions

- Blinkit 7500342003 — review. OCR contains low-confidence text; verify against the original
- Zepto 7500342102 — items, review. No line items extracted / Subtotal does not match line items / Grand total does not reconcile
- Zepto 7500342104 — items, review. OCR contains low-confidence text; verify against the original / Subtotal does not match line items / Grand total does not reconcile
- Swiggy Food 7500342304 — review. OCR contains low-confidence text; verify against the original

## Reproduce

Run from the repository root on Windows with the backend environment, the bundled test receipts in fixtures and the local OCR packages installed.

    backend/.venv/Scripts/python.exe -m ml.evaluation.benchmark_platforms
    backend/.venv/Scripts/python.exe -m ml.evaluation.score_platforms

## Zepto diagnostic

A replay of the two incomplete Zepto tables showed OCR merging columns. In the reduced-resolution WebP, the header ended in `RateAmount` and a full product row became `RagiFlakes250g149.0049.00`. In the tilted JPEG, the quantity and rate ran together as `151.00` for one item. Four product rows were missed across the two receipts. Both went to review. The other two extra reviews had correct fields and low OCR confidence.
