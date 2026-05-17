# Project Context: Price Tracker

This project is a local-first Thai desktop price tracking app. It compares product candidates from Lotus's, Watsons, Big C, Tops, and Konvy, lets the user save products to a watchlist, refresh prices, and view price history.

The app does not use login, a cloud backend, or paid external services. It runs locally with a FastAPI backend, a React frontend, SQLite storage, and an optional Tauri desktop shell.

## Repository Layout

```text
.
├── README.md
├── package.json
└── app
    ├── backend
    │   ├── app
    │   │   ├── api
    │   │   ├── adapters
    │   │   ├── services
    │   │   ├── utils
    │   │   ├── main.py
    │   │   ├── models.py
    │   │   ├── schemas.py
    │   │   ├── database.py
    │   │   └── config.py
    │   ├── tests
    │   └── pyproject.toml
    └── frontend
        ├── src
        │   ├── components
        │   ├── pages
        │   ├── lib
        │   ├── stores
        │   ├── App.tsx
        │   └── main.tsx
        ├── src-tauri
        ├── package.json
        └── vite.config.ts
```

## Technology Stack

Backend:

- FastAPI
- SQLModel
- SQLite
- Playwright
- RapidFuzz
- Pydantic
- Pytest

Frontend:

- React
- TypeScript
- Vite
- Tailwind CSS
- TanStack Query
- Zustand
- Recharts
- lucide-react

Desktop shell:

- Tauri v2
- Rust/Cargo required only for desktop packaging/dev shell

## Runtime Model

The frontend talks to the backend over HTTP at:

```text
http://127.0.0.1:8000
```

The frontend dev server runs at:

```text
http://127.0.0.1:1420
```

The backend initializes a local SQLite database at startup:

```text
app/backend/price_tracker.db
```

Database defaults are seeded from `app/backend/app/database.py`.

## Main Commands

From the repository root:

```powershell
npm run dev:backend
npm run dev:frontend
npm run build:frontend
npm run test:backend
```

Backend setup:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\backend"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[test]"
python -m playwright install chromium
```

Frontend setup:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\frontend"
npm install
```

Run backend directly:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\backend"
.\.venv\Scripts\Activate.ps1
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Run frontend directly:

```powershell
cd "C:\Users\chain\Project\Price tracker\app\frontend"
npm run dev
```

Force deterministic mock-only backend behavior:

```powershell
$env:PRICE_TRACKER_USE_MOCK_ADAPTERS="true"
```

## Backend Entry Points

- `app/backend/app/main.py`
  - Creates the FastAPI app.
  - Adds CORS for local frontend origins.
  - Runs `init_db()` on startup.
  - Includes all route modules.

- `app/backend/app/database.py`
  - Creates the SQLite engine.
  - Defines default stores, settings, and watchlist collections.
  - Seeds missing rows on startup.
  - Contains small compatibility migrations for watchlist tags.

- `app/backend/app/models.py`
  - Defines SQLModel database tables.

- `app/backend/app/schemas.py`
  - Defines API request and response models.

- `app/backend/app/config.py`
  - Defines app settings and environment variable handling.

## API Routes

Route modules live in `app/backend/app/api`.

Important endpoints:

```text
GET    /health
POST   /api/search
GET    /api/watchlist
POST   /api/watchlist
PATCH  /api/watchlist/{watched_id}
DELETE /api/watchlist/{watched_id}
GET    /api/watchlist/collections
POST   /api/watchlist/collections
PATCH  /api/watchlist/collections/{collection_id}
DELETE /api/watchlist/collections/{collection_id}
POST   /api/watchlist/refresh
GET    /api/watchlist/{watched_id}/price-history
GET    /api/settings
PATCH  /api/settings
GET    /api/stores
```

## Data Model

Main tables:

- `stores`
  - Store metadata, slug, base URL, enabled flag, adapter status.

- `settings`
  - Key-value user/app settings.

- `search_sessions`
  - One row per uncached search request.

- `product_candidates`
  - Search results after adapter fetching, normalization, scoring, and persistence.

- `watched_products`
  - Products the user added to the watchlist.

- `watchlist_collections`
  - User-facing tags/collections.

- `watchlist_item_tags`
  - Many-to-many relationship between watched products and collections.

- `price_snapshots`
  - Historical price records for watched products.

## Search Flow

The search flow starts in the React search page and ends with stored search candidates.

```text
SearchPage.tsx
-> lib/api.ts searchProducts()
-> POST /api/search
-> routes_search.py
-> services/search_service.py search_products()
-> adapters selected by get_adapters()
-> live Playwright scraping or mock fallback
-> services/matching_service.py score_and_sort_candidates()
-> ProductCandidate rows saved to SQLite
-> SearchResponse returned to frontend
```

Important search behavior:

- Search results are grouped by store slug.
- `topK` controls the max displayed candidates per store.
- Backend clamps `topK` between 1 and 10.
- Search cache is in-memory only in `_SEARCH_CACHE`.
- Cache key includes normalized query, category, selected stores, and `topK`.
- Store searches are currently limited by `max_concurrent_store_searches`, defaulting to 1.
- The frontend URL-encodes search query text before sending it.
- The backend decodes the query before searching.

## Watchlist Flow

When a user adds a candidate to the watchlist:

```text
SearchPage.tsx
-> TargetPriceDialog
-> lib/api.ts addToWatchlist()
-> POST /api/watchlist
-> routes_watchlist.py
-> services/watchlist_service.py add_to_watchlist()
-> ProductCandidate copied into WatchedProduct
-> initial PriceSnapshot created if current_price > 0
```

Watchlist items can:

- Store a target price.
- Enable or disable notifications.
- Be marked active/inactive.
- Have one or more tags/collections.
- Be deleted.
- Open the original store product URL.

## Refresh Flow

Refreshing prices is manually triggered from the frontend in the MVP.

```text
WatchlistPage.tsx
-> lib/api.ts refreshWatchlist()
-> POST /api/watchlist/refresh
-> services/watchlist_service.py refresh_watchlist()
-> loop active WatchedProduct rows
-> adapter.fetch_price(product_url)
-> create PriceSnapshot
-> check target price notification
-> return RefreshResponse
```

Notifications are frontend toast messages. There is no background refresh when the app is closed.

`app/backend/app/services/scheduler_service.py` is a placeholder extension point for future APScheduler behavior.

## Price History Flow

```text
PriceHistoryPage.tsx
-> lib/api.ts getPriceHistory()
-> GET /api/watchlist/{id}/price-history
-> services/price_service.py get_price_history()
-> ordered PriceSnapshot rows
-> Recharts chart and table in frontend
```

## Store Adapter Design

All store adapters implement the interface in:

```text
app/backend/app/adapters/base.py
```

Required methods:

```python
async def search_products(query, category=None, location=None, limit=None)
async def fetch_product_detail(product_url, location=None)
async def fetch_price(product_url, location=None)
```

Adapters return `ProductCandidateRaw`.

Current store adapter files:

- `app/backend/app/adapters/lotus.py`
- `app/backend/app/adapters/watsons.py`
- `app/backend/app/adapters/bigc.py`
- `app/backend/app/adapters/tops.py`
- `app/backend/app/adapters/konvy.py`

Mock adapters:

- `app/backend/app/adapters/mock_lotus.py`
- `app/backend/app/adapters/mock_watsons.py`
- `app/backend/app/adapters/mock_bigc.py`
- `app/backend/app/adapters/mock_tops.py`
- `app/backend/app/adapters/mock_konvy.py`
- `app/backend/app/adapters/mock_data.py`

Adapter selection:

```text
app/backend/app/adapters/__init__.py
```

Most live adapters are wrapped in `FallbackStoreAdapter`, which tries the real adapter first and then falls back to mock data if the real adapter fails or returns no rows.

Lotus has extra behavior:

- Tries live Playwright search first.
- Falls back to product sitemap/catalog search.
- Caches sitemap data in memory and on disk under `app/backend/.cache`.

Many real `fetch_price()` implementations are still not complete, so watchlist refresh often depends on fallback/mock behavior.

## Browser Scraping

Shared Playwright scraping helpers live in:

```text
app/backend/app/adapters/browser_search.py
```

This file:

- Builds store search URLs.
- Launches Chromium with Thai locale/user agent.
- Handles cookie buttons.
- Detects blocking pages.
- Extracts product cards from DOM.
- Captures JSON responses for some stores.
- Parses title, URL, image, prices, size, brand, and raw matching text.
- Deduplicates candidates.
- Returns top scored candidates.

Relevant helpers:

- `SearchPageConfig`
- `scrape_search_page`
- `build_search_url`
- `browser_search_query`
- `raw_search_item_to_candidate`
- `walk_json_for_candidates`
- `select_top_candidates`

## Matching And Normalization

Matching logic lives in:

```text
app/backend/app/services/matching_service.py
```

It scores each candidate using:

- Normalized product name similarity.
- Brand match.
- Size match.
- Keyword overlap.
- Category match when available.

Utilities:

- `app/backend/app/utils/text_normalization.py`
  - Thai/English normalization.
  - Brand aliases.
  - Search term aliases like body wash terms.

- `app/backend/app/utils/size_parser.py`
  - Parses ml, liter, g, kg, pieces, and pack sizes.

- `app/backend/app/utils/price_parser.py`
  - Parses baht/THB/currency-like price strings.

## Frontend Structure

Frontend entry:

```text
app/frontend/src/main.tsx
app/frontend/src/App.tsx
```

Pages:

- `SearchPage.tsx`
  - Search input.
  - Store filter.
  - Top-K selector.
  - Card/table view.
  - Add-to-watchlist dialog.

- `WatchlistPage.tsx`
  - Watchlist items.
  - Target price editing.
  - Notification toggle.
  - Tags/collections.
  - Manual refresh.
  - Open product pages.

- `PriceHistoryPage.tsx`
  - Product selector.
  - Price chart.
  - Snapshot table.

- `SettingsPage.tsx`
  - Refresh interval setting.
  - Default view setting.
  - Approximate location fields.
  - Store status list.

Shared frontend API/types:

- `app/frontend/src/lib/api.ts`
- `app/frontend/src/lib/types.ts`
- `app/frontend/src/lib/format.ts`
- `app/frontend/src/lib/openExternal.ts`

UI state:

- `app/frontend/src/stores/uiStore.ts`
  - Current page.
  - View mode.
  - Toast state.

Server data state:

- TanStack Query is used for watchlist, collections, settings, stores, and price history.

## Tauri

Tauri config:

```text
app/frontend/src-tauri/tauri.conf.json
```

The Tauri shell wraps the frontend dev/build output. In development, it uses:

```text
http://127.0.0.1:1420
```

The backend still needs to be running separately during development.

## Tests

Backend tests live in:

```text
app/backend/tests
```

Run:

```powershell
npm run test:backend
```

Tests force mock adapters by setting:

```text
PRICE_TRACKER_USE_MOCK_ADAPTERS=true
```

Covered areas include:

- Text normalization.
- Size parsing.
- Price parsing.
- Matching service.
- Browser search parsing helpers.
- Search API behavior.
- Search cache behavior.
- Encoded query handling.
- Adapter fallback behavior.
- Lotus adapter catalog fallback.

## Important Current Limitations

- Some live store scraping may fail due to bot protection or site changes.
- Watsons can return Access Denied and use mock fallback.
- Some live results may have price `0` when the product card does not expose a readable price.
- Most real `fetch_price()` methods are not fully implemented.
- Notifications are frontend toasts only while the app is open.
- No background refresh when the app is closed.
- Approximate location is manual settings context only; there is no IP geolocation service.
- Tauri packaging requires Rust/Cargo.

## Common Change Guide

To change API behavior:

- Start in `app/backend/app/api`.
- Then follow into the matching service in `app/backend/app/services`.
- Update schemas in `app/backend/app/schemas.py` if request/response shapes change.

To change database fields:

- Update `app/backend/app/models.py`.
- Update seed/migration logic in `app/backend/app/database.py` if needed.
- Update schemas and frontend types.

To change search result matching:

- Edit `app/backend/app/services/matching_service.py`.
- Check utilities in `app/backend/app/utils/text_normalization.py` and `size_parser.py`.
- Add/update backend tests.

To improve real scraping:

- Edit the store adapter file in `app/backend/app/adapters`.
- Reuse `SearchPageConfig` and helpers in `browser_search.py`.
- Keep `ProductCandidateRaw` as the adapter output contract.
- Keep fallback behavior intact unless explicitly changing architecture.

To change frontend API calls:

- Edit `app/frontend/src/lib/api.ts`.
- Keep `app/frontend/src/lib/types.ts` aligned with backend schemas.

To change page UI:

- Search page: `app/frontend/src/pages/SearchPage.tsx`
- Watchlist: `app/frontend/src/pages/WatchlistPage.tsx`
- Price history: `app/frontend/src/pages/PriceHistoryPage.tsx`
- Settings: `app/frontend/src/pages/SettingsPage.tsx`

## Mental Model

Think of the backend as the source of truth. It owns the SQLite database, scraping/fallback logic, search scoring, watchlist persistence, and price snapshots.

Think of the frontend as a local client. It renders pages, calls the backend API, caches server data with TanStack Query, stores small UI state with Zustand, and displays toast notifications.

Think of adapters as the unstable boundary with external store websites. They should return clean `ProductCandidateRaw` objects and let the service layer handle matching, persistence, and API response formatting.
