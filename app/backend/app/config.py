from functools import lru_cache
from pathlib import Path
from pydantic import BaseModel


class Settings(BaseModel):
    app_name: str = "Price Tracker"
    database_url: str = f"sqlite:///{Path(__file__).resolve().parents[1] / 'price_tracker.db'}"
    use_mock_adapters: bool = True
    max_candidates_per_store: int = 3
    search_cache_ttl_seconds: int = 45 * 60
    per_store_timeout_seconds: float = 4.0
    max_concurrent_store_searches: int = 3


@lru_cache
def get_settings() -> Settings:
    return Settings()
