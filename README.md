# Quick-XRay

Local-first Indian quick-commerce receipt analyzer for **Blinkit**, **Zepto**, and **Swiggy Instamart**. Upload PDFs, receipt photos, or screenshots, inspect delivery/handling/surge charges, and compare repeat-item prices across apps. Invoice processing and storage stay on your machine.

## Features

- Digital PDF text/tables and local RapidOCR for scans, mixed PDFs, JPEG/JPG, PNG and WebP receipt images. Image OCR handles EXIF orientation, transparent screenshots and overlapping strips of long screenshots. Incomplete digital PDFs can retry full-page OCR.
- 15 MB per file, 60 pages per PDF, 40 megapixels or 20,000 pixels on either edge per image. SHA-256 and platform-specific receipt-number deduplication, and individual batch results. Choose a platform manually if automatic detection fails. Animated images, HEIC and other unsupported formats must be converted to a supported format first.
- Arithmetic checks and a manual review queue with saved extraction methods and specific reasons, including uncertain numeric OCR and conflicting extraction results. Edit receipt numbers, dates, items, and amounts, then confirm against the original receipt before approving. Source files are not retained.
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
| DELETE | /orders/{order_id} | Permanently delete one receipt |
| GET | /stats/overview | Verified spend and fees, all receipt and review counts |
| GET | /stats/platforms | Verified totals per platform |
| GET | /stats/fees | Verified monthly breakdown |
| GET | /stats/spend | Verified monthly spending totals |
| GET | /stats/inflation | Verified normalized repeat-item price history |
| POST | /demo/seed | Load sample records |
| DELETE | /demo/reset | Remove only sample records |

## Checks

```powershell
# From repository root, using the backend virtual environment
backend\.venv\Scripts\python.exe -m pytest backend/tests -v
cd frontend
npm run lint
npx tsc --noEmit
npm run build
```

## Privacy and limitations

Quick-XRay is a **single-user local application**, not a public SaaS. The API has no login by design. Keep both processes bound to loopback, do not expose or forward the ports, and do not serve the application publicly. The API restricts request hosts and browser origins to protect the local ledger from unintended cross-origin writes. Public hosting or a shared demo requires a separate security and storage design; do not deploy this local configuration.

Receipt layouts and photo quality vary across platforms and revisions. The included fixtures and generated tests cover representative shapes, not every actual invoice. Keep the entire receipt visible, avoid blur and glare, and retain the originals to verify flagged receipts. Arithmetic agreement alone does not prove extraction accuracy. The price tracker reports observed historical prices, not a current price guarantee.
