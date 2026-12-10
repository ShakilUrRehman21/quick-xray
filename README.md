# Quick-XRay

Local-first Indian quick-commerce invoice analyzer for **Blinkit**, **Zepto**, and **Swiggy Instamart**. Upload PDF invoices, store structured line items and fee breakdowns in DuckDB, track hidden delivery/handling/surge fees, and monitor personal unit-price inflation across platforms.

---

## Features

- **Multi-Platform PDF Parsing**
  - Supports Blinkit, Zepto, and Swiggy Instamart invoices via `pdfplumber` table/text extraction.
  - Automatic local OCR fallback (`pypdfium2` + `rapidocr-onnxruntime`) for scanned or image-only PDFs.
  - SHA-256 `file_hash` deduplication (`HTTP 409` on duplicate uploads).
- **Arithmetic Verification & Review Queue**
  - Validates `sum(line_items) + handling_fee + delivery_fee + surge_fee + tax - discount` against `grand_total` within `₹1.00` tolerance.
  - Automatically flags mismatched invoices (`needs_review = true`) for manual reconciliation.
- **Personal Inflation & Fee Analytics**
  - Normalizes item names (stripping pack sizes, weights, and HSN codes) to track repeat purchases across platforms.
  - DuckDB SQL endpoints for spend overview, monthly fee decomposition, and item-level price history.
- **Swiss-Grid Financial Dashboard**
  - High-density Next.js App Router UI with sharp borders, tabular numbers, batch drag-and-drop PDF upload, Recharts visualizations, and inline review editing.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Backend** | Python 3.13, FastAPI, Uvicorn, DuckDB, Pydantic v2, `pdfplumber`, `pypdfium2`, `rapidocr-onnxruntime` |
| **Frontend** | Next.js (App Router), TypeScript, Tailwind CSS, Recharts, Lucide React |
| **Testing** | `pytest`, `httpx` |

---

## Project Structure

```text
quick-xray/
├── backend/
│   ├── main.py              # FastAPI app, CORS, upload, orders & analytics routes
│   ├── db.py                # Parameterized DuckDB connection & schema helpers
│   ├── models.py            # Pydantic v2 models (LineItem, ParsedOrder, etc.)
│   ├── validator.py         # Arithmetic validation & needs_review flagging
│   ├── analytics.py         # DuckDB SQL queries for overview, fees, and inflation
│   ├── requirements.txt
│   ├── parsers/
│   │   ├── base.py          # Abstract BaseParser
│   │   ├── common.py        # Shared PDF/OCR extraction & table/text parsing
│   │   ├── normalizer.py    # Canonical item name normalization
│   │   ├── blinkit.py       # BlinkitParser
│   │   ├── zepto.py         # ZeptoParser
│   │   └── swiggy.py        # SwiggyParser
│   └── tests/
│       ├── fixtures/
│       ├── test_core.py
│       ├── test_blinkit.py
│       └── test_analytics.py
└── frontend/
    ├── package.json
    └── src/
        ├── app/
        │   ├── page.tsx          # /          Overview + batch PDF upload
        │   ├── fees/page.tsx     # /fees      Hidden Fee X-Ray
        │   ├── inflation/page.tsx# /inflation Personal Inflation Tracker
        │   └── review/page.tsx   # /review    Flagged Order Review Queue
        ├── components/
        │   ├── TopNav.tsx
        │   └── PlatformBadge.tsx
        └── lib/
            ├── api.ts
            ├── format.ts
            └── types.ts
```

---

## Getting Started

### 1. Backend (FastAPI + DuckDB)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```

- API runs at `http://127.0.0.1:8000` (Swagger docs at `/docs`).
- Local database defaults to `data.duckdb` (override via `DB_PATH` environment variable).

### 2. Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

- Dashboard runs at `http://localhost:3000`.
- Connects to `http://localhost:8000` by default (override via `NEXT_PUBLIC_API_URL`).

---

## API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Health check |
| `POST` | `/upload` | Upload PDF invoice, deduplicate by SHA-256, parse, validate, and store |
| `GET` | `/orders` | List orders (optional `?needs_review=true\|false` filter) |
| `PATCH` | `/orders/{order_id}/review` | Update fees/totals on a flagged order and clear `needs_review` |
| `GET` | `/stats/overview` | Total spend, total orders, total hidden fees, hidden fee %, review count |
| `GET` | `/stats/fees` | Monthly breakdown of handling, delivery, surge fees, and discounts by platform |
| `GET` | `/stats/inflation` | Repeat-item price history, `% change`, and cheapest platform |

---

## Running Checks

```bash
# Backend tests (19 tests)
pytest backend/tests/ -v

# Frontend production build & TypeScript check
cd frontend
npm run build
```
