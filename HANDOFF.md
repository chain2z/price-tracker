# Price Tracker — Engineering Handoff

_Last updated: 2026-05-25, after a session focused on shipping a working Tauri desktop installer._

## 1. Mission

This is a Thai price-tracking desktop app for five stores (Lotus's, Watsons, Big C, Tops, Konvy). FastAPI backend does live scraping via Playwright; React frontend (Tauri shell) gives the user a search page and a watchlist. The session goal was to take the working **browser-mode** PyInstaller installer back to a real **Tauri desktop window** with all features intact, and produce one shippable `.exe`.

## 2. Current State

### Working / verified
- **Latest installer**: `app/frontend/src-tauri/target/release/bundle/nsis/Price Tracker_0.1.0_x64-setup.exe` (~250 MB, built 2026-05-22 21:40). Self-contained — bundles backend exe + Playwright Chromium + frontend dist.
- **URL-opening buttons** (`เปิดหน้าสินค้า`, `เปิดทั้งหมด`, `หน้าค้นหา`, Shopee) — confirmed by user as working in the 21:10 build that introduced `tauri-plugin-opener`. The 21:40 build only changes how the backend port is handed off; the opener code is unchanged.
- **Build pipeline**: `scripts/build-tauri.ps1` runs end-to-end (vite → Playwright stage → PyInstaller → copy to `binaries/` → tauri build → NSIS). Requires the cargo flag below (already wired into the script).

### Untested but believed working in the 21:40 installer
- Backend startup with no `'NoneType' has no attribute write` popup. Theory says yes; user has not yet confirmed they re-installed and re-tested. Verify on day-one.
- Tauri → backend handshake (port handoff via `PRICE_TRACKER_PORT` env var, Rust polls TCP until listening).

### Known open issues (user explicitly said DO NOT FIX without further direction)
See section 7 for details.
1. **Tops product images don't load in the desktop app.** Browser mode shows them fine.
2. **Failed/timeout searches get cached.** When the network blips, the error response becomes the cached result for that query for 45 min — user can't retry.
3. **Lotus & Tops APIs sometimes return low-relevance products.** User wants a fallback: if top match certainty < 60%, drop the API result and use the scraper instead.

### Half-built / dangling
- The PyInstaller browser-mode installer at `dist/installer/PriceTracker_0.1.0_x64-setup.exe` is a leftover from before the Tauri build worked. User said they want ONLY the Tauri installer. The script that produces this (`scripts/build-backend.ps1`) is still on disk but no longer the recommended path.
- Repo has **massive uncommitted state** since `v1.0.0` (740f115). No commits have been made this session. Everything desktop-build-related — `launcher.py`, the spec, the new Rust sidecar code, runtime.ts, capabilities/, scripts/build-tauri.ps1 — is uncommitted. Consider a single commit before any further edits.

### Exact next action for a fresh session
Ask the user: "Did the 21:40 installer (the one that handles the port via env var) launch without the NoneType popup?" Don't touch code until that's answered. If yes → start on issue #1 (Tops images). If no → backend launcher is still crashing on Windows — pull the traceback from `%APPDATA%\com.local.pricetracker\backend.log`.

## 3. Decisions Made (and Why)

- **Decision:** Ship as a **Tauri 2 desktop app** with the Python backend as a sidecar (PyInstaller-frozen exe bundled as a Tauri resource).
  - **Alternatives considered:** Keep PyInstaller browser-mode (opens default browser + tray icon).
  - **Reason:** User asked for a real desktop window. Tauri's IPC plus the official `tauri-plugin-opener` sidesteps the browser popup-blocker hell that bit the browser-mode build.
  - **Reversibility:** Heavy. Two-week rewrite if reversed.

- **Decision:** **Tauri picks the backend port** and passes it to the sidecar via the `PRICE_TRACKER_PORT` env var. Sidecar never writes to stdout.
  - **Alternatives considered:** Original design had sidecar print `PRICE_TRACKER_PORT=N\n` to stdout; Tauri read it via `BufReader::lines()`.
  - **Reason:** PyInstaller `console=False` (windowed) builds set `sys.stdout = None`. Writing to it crashes with `AttributeError`, which Windows surfaces as an "Unhandled exception in script" popup. The env-var hand-off has zero stdio surface.
  - **Reversibility:** Easy — both halves are short. But don't, unless you also flip the spec to `console=True` (which then makes browser-mode pop a console window).

- **Decision:** Use **`tauri-plugin-opener`** for opening URLs in the default browser; keep the custom `open_urls_in_browser_window` Rust command around as dead code.
  - **Alternatives considered:** Custom Rust command that registry-queries `HKCU\...\UrlAssociations` and spawns `chrome.exe --new-window URL`.
  - **Reason:** The custom command was working in v1.0.0 but failed silently in the bundled Tauri 2 release build on the user's machine (cursor turned to hand, click did nothing). Plugin-opener delegates to the OS handler and has been battle-tested on Tauri 2.
  - **Reversibility:** Easy. If we ever want batch tab opening with explicit `--new-window`, custom command can come back.

- **Decision:** Add `src-tauri/capabilities/default.json` with `core:default`, `opener:default`, `opener:allow-open-url`.
  - **Alternatives considered:** No capabilities file at all (Tauri auto-generates a minimal one).
  - **Reason:** Plugin-opener requires explicit `opener:*` permissions to expose `openUrl()` to the webview. Without this the bundled app silently no-ops on every URL click.
  - **Reversibility:** Trivial.

- **Decision:** Enable Tauri **devtools in release builds** (`features = ["devtools"]`).
  - **Alternatives considered:** Devtools-disabled release (Tauri default).
  - **Reason:** Without an attached debugger, an unsigned bundled app gives almost zero diagnostic surface to a user. Right-click → Inspect is invaluable while we're still chasing the Tops-image bug.
  - **Reversibility:** Trivial. Strip the feature before a public release.

- **Decision:** Backend writes to a **file log** at `<data_dir>/backend.log`. Top-level `main()` is wrapped in a try/except that logs the traceback before re-raising, so PyInstaller-windowed crashes also leave a trace.
  - **Reason:** Tauri pipes the sidecar's stdio to `Stdio::null()`; the user has no way to see Python exceptions otherwise.
  - **Reversibility:** Trivial.

- **Decision:** Cargo's TLS revocation check is **disabled** in the build script (`$env:CARGO_HTTP_CHECK_REVOKE = "false"`).
  - **Reason:** User's network can't reach OCSP/CRL endpoints, so crates.io downloads fail with `CRYPT_E_NO_REVOCATION_CHECK`. Cargo still validates the cert chain.
  - **Reversibility:** Local-machine concern only. Other dev machines may not need it.

- **Decision:** PyInstaller spec output renamed `PriceTracker` → `price-tracker-backend` (matches what Tauri's `resolve_backend_exe` looks for).
  - **Reversibility:** Trivial.

- **Decision:** **No auto-updater wired up.** Updates are manual: bump version in `tauri.conf.json` + `Cargo.toml`, rebuild, send the `.exe`. NSIS handles in-place upgrade and preserves user data.
  - **Reason:** Single user right now. Updater plugin is an hour of setup we deferred.
  - **Reversibility:** Easy to add later — see open question #1.

## 4. Architecture & Key Files

**Runtime flow (Tauri desktop):**
1. User launches `Price Tracker.exe` (Tauri shell).
2. Rust `setup()` calls `spawn_backend()` → picks free port, spawns `price-tracker-backend.exe` with `PRICE_TRACKER_SIDECAR=1`, `PRICE_TRACKER_PORT=<port>`, `PRICE_TRACKER_DATA_DIR=<%APPDATA%\com.local.pricetracker>`.
3. Rust polls TCP `127.0.0.1:<port>` until the backend binds (30s timeout).
4. Webview opens, loads frontend from `frontendDist`.
5. Frontend `main.tsx` awaits `getApiBase()` → invokes Tauri command `backend_url` → caches the URL → renders the React tree.
6. All API calls (search, watchlist, image proxy) hit `http://127.0.0.1:<port>/...`.
7. URL-open buttons call `openUrl()` from `@tauri-apps/plugin-opener`.

### Files created or significantly modified this session

| Path | Role |
|---|---|
| `app/backend/app/launcher.py` | NEW. Two-mode backend entrypoint. Sidecar mode reads port from env, never touches stdio. Browser mode keeps tray icon + `webbrowser.open`. `_silence_stdio()` replaces `sys.stdout/err = None` with `os.devnull` streams. `main()` has a try/except that logs to `backend.log` before re-raising. |
| `app/backend/app/api/routes_images.py` | NEW. `/api/image-proxy?url=...` proxies hotlink-blocked images (mainly Tops) with the right `Referer`. Logs every request via `logging.getLogger("price_tracker.image_proxy")`. Allowlist of host names — extend if a store's CDN host changes. |
| `app/backend/price-tracker-backend.spec` | NEW. PyInstaller spec for the sidecar exe. Output dir name is `price-tracker-backend`. `console=False`. Bundles frontend dist, Playwright Chromium, icons. |
| `app/backend/app/main.py` | MODIFIED. CORS allows everything (`*`) plus a `tauri.localhost` regex. Mounts `routes_images`. Serves the SPA from `_MEIPASS/frontend_dist` when frozen, falls back to `app/frontend/dist` in dev. |
| `app/backend/app/config.py` | MODIFIED. `_resolve_data_dir()` honors `PRICE_TRACKER_DATA_DIR` env var → puts SQLite + cache + logs there. |
| `app/backend/app/adapters/lotus.py` | MODIFIED. Pre-existing changes that were on the working tree at session start; not touched this session. Treat as out of scope. |
| `app/frontend/src/lib/runtime.ts` | NEW. `isTauriRuntime()`, `getApiBase()` (async, awaits `invoke('backend_url')` in Tauri with 30×200ms retry), `apiBaseSync()`, `imageProxyUrl(url, storeSlug)` that prefixes with the backend URL **only for `storeSlug === 'tops'`**. |
| `app/frontend/src/lib/openExternal.ts` | REWRITTEN. Uses `openUrl()` from `@tauri-apps/plugin-opener` in Tauri runtime, `window.open` in browser, with a last-ditch `/api/shell/open-urls` backend fallback. |
| `app/frontend/src/lib/api.ts` | MODIFIED. Every fetch path now `await getApiBase()` instead of `import.meta.env.VITE_API_BASE_URL`. |
| `app/frontend/src/main.tsx` | MODIFIED. Awaits `getApiBase()` before first render so `apiBaseSync()` returns a real URL by the time any component asks. |
| `app/frontend/src/components/ProductCard.tsx`, `components/AddByUrlDialog.tsx` | MODIFIED. Use `imageProxyUrl(...)` instead of raw `candidate.imageUrl`. |
| `app/frontend/src-tauri/src/main.rs` | REWRITTEN. `pick_free_port()`, `wait_for_listener()`, `spawn_backend()` (env-var port handoff, no stdio capture). `backend_url` Tauri command. Custom `open_urls_in_browser_window` command still registered but no longer called by frontend. Sets `tauri-plugin-opener` plugin. |
| `app/frontend/src-tauri/Cargo.toml` | MODIFIED. Adds `tauri-plugin-opener = "2"`, `once_cell = "1"`. Tauri features: `["devtools"]`. |
| `app/frontend/src-tauri/tauri.conf.json` | MODIFIED. `bundle.targets: ["nsis"]`, `bundle.resources: ["binaries/price-tracker-backend/**/*"]`, icons list, `security.csp: null`. |
| `app/frontend/src-tauri/capabilities/default.json` | NEW. Required by Tauri 2 — exposes core IPC + opener plugin to the `main` window. Do not delete. |
| `app/frontend/src-tauri/binaries/price-tracker-backend/` | NEW. PyInstaller onedir output staged for Tauri to bundle. Regenerated by the build script — don't hand-edit. |
| `app/frontend/.env.development` | NEW. `VITE_API_BASE_URL=http://127.0.0.1:8000` for `npm run dev`. Vite ignores this in production builds (`npm run build`). |
| `app/frontend/package.json` | MODIFIED. Adds `@tauri-apps/plugin-opener`. |
| `scripts/build-tauri.ps1` | NEW. The canonical end-to-end build script. Run from repo root: `& '.\scripts\build-tauri.ps1'`. **Use `powershell.exe`, not `pwsh` — the latter is not installed.** Don't pipe its output through `Tee-Object *>&1` — vite's ANSI stderr triggers a `NativeCommandError` under `$ErrorActionPreference = "Stop"`. |
| `scripts/build-backend.ps1`, `scripts/installer.nsi` | LEFTOVER from the abandoned browser-mode installer path. Don't run these unless the user explicitly asks for a browser-mode build. |

### Files that look modifiable but should be left alone
- `app/frontend/src-tauri/binaries/price-tracker-backend/_internal/**` — PyInstaller output; regenerated each build.
- `app/backend/build/**`, `app/backend/dist/**` — PyInstaller intermediates; gitignore-worthy.
- `app/backend/ms-playwright/**` — staged Chromium (~150 MB); regenerated.
- `app/frontend/src-tauri/target/**` — Cargo build output.

## 5. Gotchas & Hard-Won Knowledge

- **PyInstaller windowed builds have `sys.stdout = sys.stderr = None`.** Any code that touches them crashes the process with a Windows error dialog. The launcher now calls `_silence_stdio()` first thing. If you add new entrypoints, do the same.
- **Tauri 2 on Windows uses `http://tauri.localhost` (not https).** So mixed-content blocking is NOT the reason Tops images fail. We initially suspected this — it isn't it. The image proxy URL is constructed correctly; the actual failure mode is still unknown. Confirm with devtools' Network tab before guessing.
- **Tauri 2 requires a capabilities file in production.** Without it, custom IPC commands and plugin commands silently no-op. The "buttons turn the cursor to a hand but nothing happens" symptom is the classic signature.
- **`window.location.origin` inside a Tauri window is `http://tauri.localhost`, NOT the backend.** Anything that builds an API URL from `window.location.origin` (the pre-fix `runtime.ts` did this) will silently 404. Use `getApiBase()` / `apiBaseSync()`.
- **`apiBaseSync()` returns `null` until `getApiBase()` resolves.** `main.tsx` deliberately awaits it before first render so this never happens to a user component. Don't move that await.
- **Cargo from Windows behind a firewall can fail at TLS-revocation check.** Set `CARGO_HTTP_CHECK_REVOKE=false`. The build script does this for you.
- **PowerShell 5.1 ≠ PowerShell 7.** This box has 5.1 only — `pwsh` doesn't exist. `&&` and `||` parser errors will bite you; chain with `; if ($?) { ... }`. Native-command stderr redirection (`2>&1`, `*>&1`) under `$ErrorActionPreference = "Stop"` will abort the script on harmless warnings like vite's chunk-size notice. Just run native commands without redirection and read `$LASTEXITCODE`.
- **Tauri 2 NSIS produces output at `app/frontend/src-tauri/target/release/bundle/nsis/`.** The OLD PyInstaller-NSIS path put output at `dist/installer/`. Those are not the same file; the user is now shipping the Tauri one.
- **Backend data dir differs between the two installer types.** Tauri uses `%APPDATA%\com.local.pricetracker\`; legacy browser-mode used `%APPDATA%\PriceTracker\`. A user who switches between them appears to "lose" their watchlist — the data is still in the other dir.
- **Watsons has a one-shot stale-snapshot backfill** that fires once per app session when the watchlist opens and finds aged Watsons rows. Don't be surprised by a delayed background refresh.
- **The Cargo target dir is ~3+ GB**; clean builds take 10+ min. The session's later rebuilds are fast (~2-3 min for Rust only) because Cargo caches. Don't `cargo clean` unless you have a reason.
- **No code-signing.** SmartScreen will warn on first launch. Antivirus may false-positive on the unsigned PyInstaller exe inside the bundle. The user has been told.

## 6. Conventions In Play

- **No CLAUDE.md, no design-principles.md.** Conventions are inferred from the code:
  - Frontend is TypeScript-strict (`tsc --noEmit` is part of `npm run build`). Keep `npx tsc --noEmit` clean before any commit.
  - Thai-language UI strings are inlined in components.
  - State: Zustand stores in `src/stores/`, React Query for server state. Don't introduce Redux/Recoil/etc.
  - Backend: FastAPI + SQLModel + APScheduler (scheduler scaffolding exists but no jobs are registered).
  - Adapters under `app/backend/app/adapters/<store>.py` — one per store; same shape.
  - Tests exist at `app/backend/tests/`. Frontend has none. The user is not asking for tests — don't add them unprompted.
- **Conservative diffs.** The user has explicitly said "don't change the code" when reporting bugs they're aware of. When debugging, prefer reading + logging over refactoring.
- **Build verification = run the actual installer.** Type-checking and Cargo build success don't catch runtime issues like the stdio crash. Always test against the produced `.exe`.
- **Branch / commit hygiene:** session is still on `main`, no commits made. Everything is in the working tree. The next session should propose a single commit before adding more changes (see open question #2).

## 7. Open Questions

1. **Auto-updater?** Single user today, but if usage grows the manual-rebuild-and-resend loop is friction. User has heard a one-paragraph pitch for `tauri-plugin-updater` + GitHub Releases (~30 min setup, code-signing key required). Ask: "Do you want me to wire this up now?"
2. **Commit policy.** All the desktop-build work is uncommitted on `main` after `v1.0.0`. Should the next session commit it as a single "desktop installer" commit before further work? User has not been asked.
3. **Tops image bug (#1) — root cause unknown.** Theories ruled out: mixed content (no, both http), apiBaseSync timing (no, awaited at render). Need to inspect devtools Network tab on the live install and `%APPDATA%\com.local.pricetracker\backend.log` to see if `/api/image-proxy?...` is even being called and what status it returns. Ask the user to share that.
4. **Timeout-error caching (#2).** The current cache (`_SEARCH_CACHE`) stores whatever `SearchResponse` was constructed, including error/empty states. Fix would be to skip caching when any store status is `timeout`/`adapter_blocked` — but user said don't fix yet. Ask before implementing.
5. **60% match-score fallback (#3).** User wants: if the Lotus/Tops API result's top match score is below 60%, drop it and use the scraper instead. Need to look at `app/backend/app/services/matching_service.py:score_and_sort_candidates` and the Lotus/Tops adapters to understand where the cutoff would fit. Plumbing exists (`matchScore` is already on `ProductCandidate`) but no fallback path is wired. Ask before implementing.
6. **Watchlist data-dir migration.** If a user installs the Tauri build over the old browser-mode one, their old watchlist is at `%APPDATA%\PriceTracker\` and the new app looks at `%APPDATA%\com.local.pricetracker\`. Should we migrate on first run? Not asked.

## 8. Do Not Touch

- **`v1.0.0` tag and history.** It's the agreed-upon clean baseline.
- **Open-issue list in section 7 (Tops images, timeout caching, 60% fallback).** The user explicitly said: do **not** fix without their go-ahead.
- **The custom `open_urls_in_browser_window` Rust command.** It's dead code now (frontend uses plugin-opener), but harmless. Don't remove until we're sure plugin-opener is sticking.
- **`scripts/build-backend.ps1` and `scripts/installer.nsi`.** Old browser-mode build path. Don't run, don't delete — leaving them in case we ever want the alternative installer back.
- **`app/backend/app/adapters/lotus.py`.** Already modified on the working tree at session start; we made no changes. Untouched until issue #3 is unlocked.
- **`%APPDATA%\com.local.pricetracker\`** on the user's machine. Don't suggest commands that delete it; that's their data.
- **`.env.development`.** Vite-only dev override; don't try to use it for prod builds.

## 9. Resume Command

> Read `HANDOFF.md`. Then ask the user only one question first: "Did the 21:40 installer launch without the `NoneType has no attribute write` popup?" Do not touch any code until they answer. If yes, ask whether they want to start on issue #1 (Tops images) or one of the others — do not assume. Do not fix any of the open issues in section 7 without explicit user direction. Do not commit anything without asking. Confirm before making any change outside `app/backend/app/api/routes_images.py`, `app/backend/app/services/`, or `app/frontend/src/`.
