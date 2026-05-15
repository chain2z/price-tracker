import os

os.environ["PRICE_TRACKER_USE_MOCK_ADAPTERS"] = "true"

from app.config import get_settings  # noqa: E402


get_settings.cache_clear()
