from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter


class LotusAdapter(StoreAdapter):
    slug = "lotus"
    name = "Lotus's Thailand"

    async def search_products(self, query: str, category: str | None = None, location: LocationContext | None = None) -> list[ProductCandidateRaw]:
        # TODO: Inspect Lotus's website/API and choose HTTP, HTML parsing, or Playwright strategy.
        raise AdapterNotImplementedError("Lotus's real adapter is not implemented yet.")

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Lotus's real adapter is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Lotus's real adapter is not implemented yet.")
