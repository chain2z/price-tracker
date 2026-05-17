# Price Tracker

Thai desktop price tracking app for comparing product candidates from Lotus's, Watsons, Big C, Tops, and Konvy. This MVP runs locally, stores data in SQLite, uses live Playwright search where available, and reports a Thai store-status reason when a live store search is blocked, times out, or returns no products.

## Current Status

- Frontend: Tauri scaffold + React + TypeScript + Tailwind CSS + TanStack Query + Zustand + Recharts.
- Backend: FastAPI + SQLite + SQLModel.
- Store data: live Playwright search for Lotus's, Big C, Tops, Konvy, and best-effort Watsons, with Thai status messages when a store is blocked, times out, or returns no products.
- Notifications: frontend toast messages while the app/backend are open.
- No login, no cloud backend, no paid services.

## Architecture

```text
app/frontend   React UI and Tauri shell
app/backend    FastAPI API, SQLite models, services, and store adapter boundary
```

The frontend talks to `http://127.0.0.1:8000`. The backend initializes `app/backend/price_tracker.db` on startup and seeds store/settings rows.

## Install

Backend:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m playwright install chromium
```

Frontend:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\frontend"
npm install
```

Tauri desktop builds require Rust/Cargo. Install Rust from:

```text
https://www.rust-lang.org/tools/install
```

## Run

Backend:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\backend"
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend web dev shell:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\frontend"
npm run dev
```

Tauri shell after Rust is installed:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\frontend"
npm run tauri dev
```

Seed/reset default rows:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\backend"
python -m app.seed
```

## API Endpoints

- `GET /health`
- `POST /api/search`
- `GET /api/watchlist`
- `POST /api/watchlist`
- `PATCH /api/watchlist/{id}`
- `DELETE /api/watchlist/{id}`
- `POST /api/watchlist/refresh`
- `GET /api/watchlist/{id}/price-history`
- `GET /api/settings`
- `PATCH /api/settings`
- `GET /api/stores`

## Store Adapter Design

All stores implement `StoreAdapter` in `app/backend/app/adapters/base.py`:

- `search_products(query, category=None, location=None, limit=None)`
- `fetch_product_detail(product_url, location=None)`
- `fetch_price(product_url, location=None)`

Current adapter behavior:

- Lotus's: tries the live Playwright search page first for real product names, prices, images, and URLs; falls back to the public product sitemap if live search fails.
- Big C: tries the live Playwright search page and reports a Thai status reason if blocked, timed out, or empty.
- Watsons: tries the live Playwright search page and reports a Thai status reason if blocked, timed out, or empty.
- Tops: tries the rendered search page with the exact Thai query first, then a small Thai-only query fallback for broad product terms when needed.
- Konvy: tries the live Playwright search page and reports a Thai status reason if blocked, timed out, or empty.
- Search result count is controlled by the frontend Top K selector and the backend `topK` request field. It defaults to 3 and is capped at 10 per store to keep scraping and caching bounded.
- To force deterministic mock-only mode for tests or demos, run the backend with `PRICE_TRACKER_USE_MOCK_ADAPTERS=true`.

Files to edit first for deeper real scraping:

- `app/backend/app/adapters/lotus.py`
- `app/backend/app/adapters/watsons.py`
- `app/backend/app/adapters/bigc.py`
- `app/backend/app/adapters/tops.py`
- `app/backend/app/adapters/konvy.py`
- `app/backend/app/adapters/__init__.py` for adapter selection.

Real scraping requires inspecting each store website/API and respecting terms of service. Price, stock, delivery fee, and membership price may vary by location, promotion, and time.

## MVP Limitations

- Some live results can still have unknown price if the store page does not expose a price in the rendered product card.
- Watsons may return a blocked status when its site returns Access Denied.
- Local notifications only work while the app is open.
- No background refresh when the app is completely closed.
- Approximate location is manually entered and not based on a paid IP geolocation API.
- Tauri packaging needs Rust/Cargo installed locally.

## Verification

```powershell
cd "C:\Users\chain\Project\Price tracker"
npm run build:frontend
npm run test:backend
```

## Future Roadmap

- Implement real store adapters with per-store strategy and parser tests.
- Add Tauri-native notifications as an optional wrapper around toast notifications.
- Add import/export for watchlist data.
- Add richer price history filters and more store categories.
