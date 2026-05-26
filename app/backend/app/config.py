from functools import lru_cache
import os
from pathlib import Path
from pydantic import BaseModel, Field


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _resolve_data_dir() -> Path:
    override = os.getenv("PRICE_TRACKER_DATA_DIR")
    if override:
        path = Path(override).expanduser()
    else:
        path = Path(__file__).resolve().parents[1]
    path.mkdir(parents=True, exist_ok=True)
    return path


_DATA_DIR = _resolve_data_dir()
_CACHE_DIR = _DATA_DIR / ".cache"
_LOGS_DIR = _DATA_DIR / ".logs"
_CACHE_DIR.mkdir(parents=True, exist_ok=True)
_LOGS_DIR.mkdir(parents=True, exist_ok=True)


class Settings(BaseModel):
    app_name: str = "Price Tracker"
    data_dir: Path = _DATA_DIR
    cache_dir: Path = _CACHE_DIR
    logs_dir: Path = _LOGS_DIR
    database_url: str = f"sqlite:///{_DATA_DIR / 'price_tracker.db'}"
    use_mock_adapters: bool = Field(default_factory=lambda: _env_bool("PRICE_TRACKER_USE_MOCK_ADAPTERS", False))
    max_candidates_per_store: int = 3
    search_cache_ttl_seconds: int = 45 * 60
    per_store_timeout_seconds: float = 60.0
    max_concurrent_store_searches: int = 5


@lru_cache
def get_settings() -> Settings:
    return Settings()
