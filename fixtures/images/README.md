# Synthetic receipt image fixtures

These are fictional receipts, clearly labelled for testing, not valid purchase documents. They have distinct receipt numbers from the PDF fixtures in `fixtures/pdf` and can be uploaded together with those PDFs.

| File | Scenario | Expected outcome |
| --- | --- | --- |
| 01_blinkit_receipt.png | Long scrolling screenshot | Verified total INR 101 |
| 02_zepto_receipt.jpg | JPEG receipt | Verified total INR 103 |
| 03_instamart_review.webp | WebP receipt with a deliberate INR 10 total mismatch | Needs review; printed 85, calculated 75 |

On an empty ledger, the three uploads should produce three receipts, one pending review, and INR 204 in verified spending. These are regular uploads, not seeded sample data, so delete them individually when finished or use a separate test database.
