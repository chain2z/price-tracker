from contextlib import asynccontextmanager
import os
from pathlib import Path
import sys

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_images import router as images_router
from app.api.routes_prices import router as prices_router
from app.api.routes_search import router as search_router
from app.api.routes_shell import router as shell_router
from app.api.routes_watchlist import router as watchlist_router
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Price Tracker API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_origin_regex=r"^(https?://(tauri\.localhost|localhost|127\.0\.0\.1)(:\d+)?)$",
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search_router)
app.include_router(watchlist_router)
app.include_router(prices_router)
app.include_router(shell_router)
app.include_router(images_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


def _frontend_dist_dir() -> Path | None:
    """Locate the built React app.

    When PyInstaller-frozen we ship the dist folder alongside the exe via
    `--add-data`, which lands under `sys._MEIPASS/frontend_dist`. In a normal
    dev run (uvicorn --reload) we fall back to the project tree so you can
    smoke-test the prod bundle locally without rebuilding.
    """
    override = os.getenv("PRICE_TRACKER_FRONTEND_DIST")
    if override:
        path = Path(override)
        return path if path.is_dir() else None

    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        path = Path(meipass) / "frontend_dist"
        if path.is_dir():
            return path

    # Dev fallback: app/frontend/dist relative to this file.
    dev_path = Path(__file__).resolve().parents[2] / "frontend" / "dist"
    if dev_path.is_dir():
        return dev_path
    return None


_FRONTEND_DIR = _frontend_dist_dir()


if _FRONTEND_DIR is not None:
    assets_dir = _FRONTEND_DIR / "assets"
    if assets_dir.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/")
    def _index() -> FileResponse:
        return FileResponse(str(_FRONTEND_DIR / "index.html"))

    @app.get("/{full_path:path}")
    def _spa_fallback(full_path: str) -> FileResponse:
        # API routes are matched by their explicit prefixes above; anything
        # left over is a frontend route (SPA). Serve files from dist if they
        # exist on disk, otherwise fall back to index.html.
        if full_path.startswith(("api/", "health")):
            raise HTTPException(status_code=404)
        candidate = _FRONTEND_DIR / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(_FRONTEND_DIR / "index.html"))
