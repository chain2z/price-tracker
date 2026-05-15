from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter


class BigCAdapter(StoreAdapter):
    slug = "bigc"
    name = "Big C Thailand"

    async def search_products(self, query: str, category: str | None = None, location: LocationContext | None = None) -> list[ProductCandidateRaw]:
        # TODO: Inspect Big C website/API and decide whether HTTP, HTML, or Playwright is required.
        raise AdapterNotImplementedError("Big C real adapter is not implemented yet.")

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C real adapter is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C real adapter is not implemented yet.")
