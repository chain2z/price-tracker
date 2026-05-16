from app.adapters.base import LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.bigc import BigCAdapter
from app.adapters.konvy import KonvyAdapter
from app.adapters.lotus import LotusAdapter
from app.adapters.mock_bigc import MockBigCAdapter
from app.adapters.mock_konvy import MockKonvyAdapter
from app.adapters.mock_lotus import MockLotusAdapter
from app.adapters.mock_tops import MockTopsAdapter
from app.adapters.mock_watsons import MockWatsonsAdapter
from app.adapters.tops import TopsAdapter
from app.adapters.watsons import WatsonsAdapter
from app.config import get_settings


class FallbackStoreAdapter(StoreAdapter):
    def __init__(self, real_adapter: StoreAdapter, fallback_adapter: StoreAdapter) -> None:
        self.real_adapter = real_adapter
        self.fallback_adapter = fallback_adapter
        self.slug = real_adapter.slug
        self.name = real_adapter.name
        self.last_fallback_reason: str | None = None

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        self.last_fallback_reason = None
        try:
            rows = await self.real_adapter.search_products(query, category, location, limit)
            if rows:
                return rows
            self.last_fallback_reason = "real_adapter_empty"
        except Exception as exc:
            self.last_fallback_reason = f"{type(exc).__name__}: {exc}"
        rows = await self.fallback_adapter.search_products(query, category, location, limit)
        for row in rows:
            row.raw_payload["fallback_source"] = "mock"
            row.raw_payload["real_adapter_issue"] = self.last_fallback_reason
        return rows

    async def fetch_product_detail(
        self,
        product_url: str,
        location: LocationContext | None = None,
    ) -> ProductCandidateRaw | None:
        try:
            row = await self.real_adapter.fetch_product_detail(product_url, location)
            if row:
                return row
        except Exception:
            pass
        return await self.fallback_adapter.fetch_product_detail(product_url, location)

    async def fetch_price(
        self,
        product_url: str,
        location: LocationContext | None = None,
    ) -> ProductCandidateRaw | None:
        try:
            row = await self.real_adapter.fetch_price(product_url, location)
            if row and row.current_price > 0:
                return row
        except Exception:
            pass
        return await self.fallback_adapter.fetch_price(product_url, location)


def get_mock_adapters():
    return {
        "lotus": MockLotusAdapter(),
        "watsons": MockWatsonsAdapter(),
        "bigc": MockBigCAdapter(),
        "tops": MockTopsAdapter(),
        "konvy": MockKonvyAdapter(),
    }


def get_adapters():
    if get_settings().use_mock_adapters:
        return get_mock_adapters()

    return {
        "lotus": FallbackStoreAdapter(LotusAdapter(), MockLotusAdapter()),
        "watsons": FallbackStoreAdapter(WatsonsAdapter(), MockWatsonsAdapter()),
        "bigc": FallbackStoreAdapter(BigCAdapter(), MockBigCAdapter()),
        "tops": TopsAdapter(),
        "konvy": FallbackStoreAdapter(KonvyAdapter(), MockKonvyAdapter()),
    }
