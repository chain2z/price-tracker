from app.adapters.base import LocationContext, ProductCandidateRaw, StoreAdapter
from app.adapters.mock_data import make_mock_products


class MockLotusAdapter(StoreAdapter):
    slug = "lotus"
    name = "Lotus's Thailand"

    def __init__(self) -> None:
        self.products = make_mock_products(self.slug, self.name, "https://www.lotuss.com/th/mock", -4)

    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        return [item for item in self.products if not category or item.category == category]

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return next((item for item in self.products if item.product_url == product_url), None)

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        return await self.fetch_product_detail(product_url, location)
