# Private receipt benchmark

Use this for receipts that have never informed parser, model or threshold changes. The existing Swiggy screenshots and synthetic suite belong to development. Keep newly collected screenshots, PDFs and their labels under the ignored directory `ml/data/holdout/`.

1. Choose receipts from a range of merchants, layouts, devices and image qualities. Keep alternate images of the same order together. Put other known development files in `ml/data/development/`.
2. Transcribe the visible fields before seeing the predictions. Have a second reader check any uncertain labels. Record the current code revision and model version.
3. Create `ml/data/holdout/labels.json` next to the files. The following example is fictional.

```json
[
  {
    "file": "receipt-001.jpg",
    "service": "Swiggy Food",
    "receipt": "EXAMPLE-001",
    "date": null,
    "month_day": "03-14",
    "items": [["Tea", 2, 80]],
    "fees": [10, 0, 0, 4, 15],
    "total": 79,
    "review": true
  }
]
```

Use `Blinkit`, `Zepto`, `Instamart` or `Swiggy Food`. Each item contains the printed name, quantity and line total. Fees are handling (including platform and packaging), delivery, surge, taxes and the positive discount amount, in rupees. Enter a full date as `YYYY-MM-DD` and omit `month_day` when the year is printed. Use a null date and omit `month_day` when no date is visible. Set `review` to the expected review decision, including true for any incomplete date. Only include receipts with known line items.

From the project root, run the following in a dedicated process.

```powershell
backend\.venv\Scripts\python.exe -m ml.evaluation.holdout
```

The runner checks exact file hashes against the local Swiggy development screenshots, development directory and project fixtures. It rejects duplicate files and repeated platform/order pairs within the manifest. It cannot identify every resized copy or check training files it cannot access.

The API receives each file in an in-memory ledger. A manual platform retry after a 422 earns no automatic detection credit. The command prints aggregate counts and median seconds without saving receipt predictions. Divide `complete` by `n` for the fraction passing every check. Item F1 compares normalized names, quantities and line totals. Report incorrect approvals separately. Once a case informs a fix, move it to the development set and reserve new receipts for the next independent evaluation.
