# Quick-XRay

Local-first Indian commerce receipt analyzer for **Blinkit**, **Zepto**, and **Swiggy** (Instamart and restaurant order-history bills). Upload PDFs, receipt photos, or screenshots, inspect delivery/handling/surge charges, and compare repeat-item prices across apps. Invoice processing and storage stay on your machine.

## Features

- Local model suggestions for incomplete image uploads when the optional checkpoint is installed. In review, select **Add** under **Possible missing items**, check the details against the receipt, then verify the order. Suggestions stay separate from the ledger items until you add them and save.
- Digital PDF text/tables and local RapidOCR for scans, mixed PDFs, JPEG/JPG, PNG and WebP receipt images. Image OCR handles EXIF orientation, transparent screenshots and overlapping strips of long screenshots. Incomplete digital PDFs can retry full-page OCR.
- 15 MB per file, 60 pages per PDF, 40 megapixels or 20,000 pixels on either edge per image. SHA-256 and platform-specific receipt-number deduplication, and individual batch results. Choose a platform manually if automatic detection fails. Animated images, HEIC and other unsupported formats must be converted to a supported format first.
- Arithmetic checks and a manual review queue with saved extraction methods and specific reasons, including uncertain numeric OCR and conflicting extraction results. Edit receipt numbers, dates, items, and amounts, then confirm against the original receipt before approving. Source files are not retained.
- Food-order bill screenshots: parse the bill-details region, ignore unrelated help/refund thread text, recognize restaurant packaging and GST-inclusive platform charges, and avoid counting a displayed original delivery fee when delivery is explicitly free. A date with no year remains pending review.
- Responsive receipt-led workspace, verified-spend overview, fee breakdowns and historical fee simulator, normalized price history, and searchable review queue.
- Verified-only spending, monthly fee, and product price analytics. Normalized prices use a consistent unit (L, kg, pc, or per item); incompatible pack units are excluded rather than compared.
- Receipt search and server-side pagination; analytics are computed independently of displayed pages.
- Optional sample receipts. Clear Samples removes only seeded sample data, not uploaded receipts.

## Local quick start

Requirements: Python 3.13, Node.js and npm. No account, cloud service, or API key is needed.

**Windows shortcut:** After completing the backend and frontend dependency setup below, double-click `start-local.cmd` in the repository root to start both servers in separate terminal windows. Once both are ready, open http://127.0.0.1:3000 in your browser. Stop with Ctrl+C in each server window.

### Backend

From the repository root:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

On macOS/Linux, activate with `source .venv/bin/activate` instead.

The API is at http://127.0.0.1:8000 (Swagger: /docs). The database lives in `backend/data.duckdb` by default, independent of your working directory. Set `DB_PATH` to use another file. Back up the database only after stopping the backend.

### Frontend

In a second terminal from the repository root:

```powershell
cd frontend
npm ci
npm run dev
```

Open http://localhost:3000. The frontend defaults to http://localhost:8000; override `NEXT_PUBLIC_API_URL` only for another trusted local API.

### Optional Docker backend

From the repository root, run `docker compose up --build`, then start the frontend as above. The backend port is published on loopback only. Its DuckDB database is stored in the named `quick_xray_data` volume. Stopping or recreating the container preserves that volume; **do not remove the volume unless you want to erase the database**.

The default image includes the inference code. To enable optional item suggestions, mount only the trained checkpoint directory read-only at `/models/rounds` and set `QUICK_XRAY_ML_DATA=/models` on the API service. Keep private datasets outside the image. The default image does not include Tesseract.

## Architecture

- `backend/main.py`: FastAPI routes, upload orchestration, local request safeguards
- `backend/db.py`: DuckDB persistence, filtered/paginated reads, review updates
- `backend/models.py`, `validator.py`: data contracts and reconciliation
- `backend/parsers/`: platform detection, shared PDF/OCR extraction and normalization
- `backend/analytics.py`: verified-only financial and normalized price analytics
- `frontend/src/app/`: Next.js overview, fees, inflation, review routes
- `frontend/src/components/LedgerContext.tsx`: shared aggregate data
- `frontend/src/lib/usePagedOrders.ts`: paginated receipt data and search

## API

| Method | Endpoint | Description |
| --- | --- | --- |
| GET | /health | Local health check |
| POST | /upload | Extract, reconcile, and store a PDF or supported image; optional platform hint |
| GET | /orders | Paginated receipts; optional platform, search, needs_review, limit, offset |
| PATCH | /orders/{order_id}/review | Edit totals, line items, date; revalidate before approval |
| DELETE | /orders?expected_count=N | Reset the entire ledger only if its current receipt count still matches N |
| DELETE | /orders/{order_id} | Permanently delete one receipt |
| GET | /stats/overview | Verified spend and fees, all receipt and review counts |
| GET | /stats/platforms | Verified totals per platform |
| GET | /stats/fees | Verified monthly breakdown |
| GET | /stats/spend | Verified monthly spending totals |
| GET | /stats/inflation | Verified normalized repeat-item price history |
| POST | /demo/seed | Load sample records |
| DELETE | /demo/reset | Remove only sample records |

### Model and evaluation code

- `backend/receipt_ml/` contains local inference, vocabulary repair and the optional Tesseract bridge.
- `ml/training/` contains cache preparation, training and checkpoint selection.
- `ml/evaluation/` contains offline benchmarks, scoring and reports.
- `ml/tests/` contains model and evaluation tests.
- `ml/data/` contains ignored local inputs, caches, labels, reports and model weights. Keep personal receipts here.
- `fixtures/images/` and `fixtures/pdf/` contain nine named fictional test receipts.

Run the module commands below from the repository root. Install the optional research dependencies in the separate ML environment. The app runs without that environment.

## Checks

```powershell
# From repository root, using the backend virtual environment
backend\.venv\Scripts\python.exe -m pytest backend/tests -v
cd frontend
npm run format:check
npm run lint
npx tsc --noEmit
npm run build
```

The backend pins direct dependencies, including DuckDB 2.0.1. Reset tests exercise foreign keys, stale receipt counts, rollback and reuse of the same database. Run these tests before updating DuckDB. Always use a disposable database for manual reset tests.

## Platform benchmarks

See [platform results](ml/PLATFORM_BENCHMARK.md) for the synthetic regression suite. The [private benchmark guide](ml/HOLDOUT.md) describes how to evaluate a new set of real receipts. The 14 existing Swiggy screenshots informed development and count as regression cases.

## Offline OCR benchmark

Run `ml\prepare.cmd` once with internet access to cache the datasets. With both Python environments installed, run the following from the repository root.

```powershell
ml\.venv\Scripts\python.exe -m ml.tests.test_benchmark
ml\.venv\Scripts\python.exe -m ml.evaluation.benchmark --limit 10
```

This samples up to ten images per held-out split with a fixed seed. Omit `--limit 10` for all 361 images. Aggregate counts go to `ml/data/benchmark-10.json` or `ml/data/benchmark.json`. The worker runs image OCR and the shared text parser directly, bypassing upload and ledger storage. Platform matches are counted separately.

Compare `names_in_text` and `names_matched` against `labeled_names`. The first checks normalized substrings anywhere in the OCR text. The second requires an exact normalized item name and counts duplicates only once per matching row. Compare `total_correct` against `labeled_totals` for exact numeric matches. Missing labels are excluded from total scoring. These datasets cover photographed receipts and GST invoices. Assess delivery app screenshots separately.

### Product name experiment

After dataset preparation, run these commands from the repository root.

```powershell
ml\.venv\Scripts\python.exe -m ml.training.cache_layout
ml\.venv\Scripts\python.exe -m ml.training.train_layout
ml\.venv\Scripts\python.exe -m ml.training.train_layout --evaluate-only
ml\.venv\Scripts\python.exe -m unittest discover -s ml/tests
```

The first command caches public dataset OCR text and coordinates under the ignored `ml/data/layout-v1` directory. Use a fresh cache after changing OCR or dataset versions. Training starts with CORD annotations excluding conflicting duplicates. The network learns to identify individual product name boxes from geometry, neighboring boxes and character statistics. Fine-tuning uses 20 synthetic GST training invoices and replays some CORD examples. GST positives require an exact normalized description match, so OCR errors and split names can introduce incorrect negative labels.

The experiment saves `cord-base.npz`, `gst-tuned.npz` and `layout-results.json` under `ml/data`. Evaluation uses the same 40 held-out images as the ten-per-source benchmark. Precision measures how many proposed names match labels. Recall measures how many labeled names were found. F1 combines both. The experiment does not change the running app, OCR engine, quantities, prices or totals.

### Expanded product name experiment

Run the preceding experiment once to create the comparison checkpoint. Then run the following from the project root.

```powershell
ml\.venv\Scripts\python.exe -m ml.training.cache_layout --expanded
ml\.venv\Scripts\python.exe -m ml.training.train_context
ml\.venv\Scripts\python.exe -m ml.training.train_context --evaluate-only
```

This version separates annotated keys from values and learns character patterns from the training boxes. It adapts the layout model on 50 GST invoices and 12 CORD images, then selects the score blend and cutoff on 16 validation images. Predictions preserve the original OCR strings. The saved model and report are in `ml/data/context-v2.npz` and `ml/data/context-results.json`.

The comparison uses the same 40 images as the original experiment. An exact receipt requires all normalized product names with correct duplicate counts, regardless of order. The unseen subset uses names absent from the expanded training labels for both models. The synthetic product catalog repeats across splits, so generalization to new products needs separate evaluation.

### Training rounds and independent evaluation

After creating the expanded experiment checkpoint, run the following commands.

```powershell
ml\.venv\Scripts\python.exe -m ml.training.cache_layout --extended
ml\.venv\Scripts\python.exe -m ml.training.train_rounds --train-only
ml\.venv\Scripts\python.exe -m ml.training.train_rounds --evaluate-only
```

This experiment adapts the V2 model on 42 CORD and 70 GST training images. It uses product names from the training partitions to join fragments and suggest spelling repairs. These guesses can be wrong. In particular, the synthetic GST catalog repeats across splits. Keep original OCR text for review.

Training selects the correction cutoff, blend and acceptance threshold using 32 validation images. It stops at 90% validation product-name F1 or after the configured checkpoint grid. The saved files under `ml/data/rounds` include weights, configuration, training vocabulary, validation history and evaluation results. Keep the configuration and vocabulary with the weights.

The report separates the original 40 images from an additional 24 images, six per dataset. Both sets are now evaluated. Reserve new images for future independent tests. The reported F1 uses normalized exact product names, counting repeated names separately. The box F1 ceiling assumes perfect selection of all matching names present after preprocessing. The bundled recognizer lacks Devanagari and Kannada characters. Additional training of the box selector alone cannot recover absent names. The app does not automatically apply these experimental corrections.

### Optional model suggestions in the web app

The native backend checks for `best.npz`, `vocabulary.json` and `config.json` in `ml/data/rounds` after the training steps above. These generated files are ignored by Git. A checkout without them and the default backend-only Docker image continue to use the regular parser. No model download happens during uploads.

For images with missing items, a subtotal shortfall or an unreconciled grand total, the API runs inference locally. It caches one checkpoint and reloads it when the weights, vocabulary or configuration change. Receipt-specific vocabulary lookups are cleared after each request. Tesseract runs only when the three language files are present and has a 30-second timeout. If the optional model fails, manual review remains available. PDFs use the regular parser.

The model proposes names. Printed quantities and line totals are suggested only for matching invoice rows where quantity times rate agrees with the amount to within one paisa. Otherwise enter both fields manually. Suggestions are saved with pending orders and cleared on approval. Old uploads cannot be reprocessed automatically because the source images are not retained.

### Optional multilingual product name extraction

Install Tesseract 5 and run `ml\download-languages.cmd` on Windows to install and verify the English, Hindi and Kannada language files in `ml/data/tessdata`. The download requires internet access. Once the models and training-round checkpoint are present, recognition runs offline.

To inspect a single image without importing it into the ledger, replace the example path below.

```powershell
ml\.venv\Scripts\python.exe -m ml.read_receipt "C:\Receipts\example.png"
```

The standalone command prints V3 predictions and additional candidate names from invoice rows. The additional pass uses Tesseract, commodity codes and quantity/rate rows. Check candidates against the image.

To compare the same pipeline on the public dataset images, run the following after the training rounds.

```powershell
ml\.venv\Scripts\python.exe -m ml.training.cache_layout --holdout
ml\.venv\Scripts\python.exe -m ml.training.cache_layout --reserve
ml\.venv\Scripts\python.exe -m ml.evaluation.tess_rows
ml\.venv\Scripts\python.exe -m ml.evaluation.multilingual
```

The TSV word boxes are cached locally as JSON in `ml/data/tess-rows`. Refresh the cache when changing language files or OCR settings. The report in `ml/data/rounds/multilingual.json` scores product names with Unicode vowel marks preserved. The original and second samples were used in development. A further 24 images tested the first multilingual pass. Only the final eight reserve images were unseen when checking the mixed-script filter. Combined figures pool all 96 images and count each labeled product occurrence. The filter can miss short or mixed-language names.

### Independent benchmark and synthetic receipt tests

Run these commands after training the V3 checkpoint and installing the three Tesseract language files. The fictional receipt renderer uses Arial, Calibri and Segoe UI from Windows.

```powershell
ml\.venv\Scripts\python.exe -m ml.evaluation.collect_independent
ml\.venv\Scripts\python.exe -m ml.evaluation.receipt_suites
ml\.venv\Scripts\python.exe -m ml.evaluation.score_independent
ml\.venv\Scripts\python.exe -m ml.evaluation.report_independent
```

The first command selects positions 25 through 40 from each seeded CORD test, synthetic GST test and regional evaluation ordering. The injection set has no unused rows. The second generates 24 fictional orders in memory and reads the optional sample images in `fixtures/images`. OCR outputs are cached under `ml/data/independent`. Use a fresh cache if the OCR engine or inputs change. Neither command touches the ledger.

Read `ml/data/rounds/independent.md` for product-name accuracy, uncertainty intervals and printed totals. The matching JSON contains per-group counts. The fallback is an exploratory comparison and does not change the web app.

Run `ml\.venv\Scripts\python.exe -m ml.evaluation.benchmark_hybrid` to replay the cached OCR through the current shared parser and suggestion logic. The report at `ml/data/rounds/hybrid.json` separates parsed names from the list including every suggestion. It bypasses platform identification and does not measure approval accuracy. The previous parser scores use the original cache. Regenerating that cache also refreshes this baseline.

## Privacy and limitations

Quick-XRay is a **single-user local application**, not a public SaaS. The API has no login by design. Keep both processes bound to loopback, do not expose or forward the ports, and do not serve the application publicly. The API restricts request hosts and browser origins to protect the local ledger from unintended cross-origin writes. Public hosting or a shared demo requires a separate security and storage design; do not deploy this local configuration.

Receipt layouts and photo quality vary across platforms and revisions. The included fixtures and generated tests cover representative shapes, not every actual invoice. Keep the entire receipt visible, avoid blur and glare, and retain the originals to verify flagged receipts. Arithmetic agreement alone does not prove extraction accuracy. The price tracker reports observed historical prices, not a current price guarantee.
