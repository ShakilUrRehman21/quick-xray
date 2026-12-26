# Synthetic receipt test set

These are fictional, visibly marked test receipts, not real transactions or valid invoices. Upload the six PDFs together using Quick-XRay's Import receipts action. The dataset contains repeated products over three months, all three supported platforms, fees and discounts, two image-only scanned receipts, and one deliberately incorrect printed total.

| File | Extraction | Printed total (INR) | Expected result |
| --- | --- | ---: | --- |
| 01_blinkit_digital_oct.pdf | PDF text | 138 | Verified |
| 02_zepto_digital_oct.pdf | PDF text | 133 | Verified |
| 03_instamart_digital_nov.pdf | PDF text | 166 | Verified |
| 04_blinkit_scanned_nov.pdf | OCR | 150 | Verified |
| 05_zepto_scanned_dec.pdf | OCR | 167 | Verified |
| 06_instamart_review_mismatch.pdf | PDF text | 216 | Needs review (calculated total is 206) |

On an empty ledger, expect six receipts, one pending review, verified spend of INR 754, and verified extra fees of INR 100. Uploading the same files again should produce duplicate results. These receipts use normal import behavior, so they are not removed by Clear sample data. Delete them individually when finished or use a separate test database.
