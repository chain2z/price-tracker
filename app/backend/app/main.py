from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes_prices import router as prices_router
from app.api.routes_search import router as search_router
from app.api.routes_settings import router as settings_router
from app.api.routes_shell import router as shell_router
from app.api.routes_stores import router as stores_router
from app.api.routes_watchlist import router as watchlist_router
from app.database import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="Price Tracker API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:1420", "http://127.0.0.1:1420", "http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(search_router)
app.include_router(watchlist_router)
app.include_router(prices_router)
app.include_router(settings_router)
app.include_router(stores_router)
app.include_router(shell_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
