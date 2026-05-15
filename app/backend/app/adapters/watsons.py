from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter


class WatsonsAdapter(StoreAdapter):
    slug = "watsons"
    name = "Watsons Thailand"

    async def search_products(self, query: str, category: str | None = None, location: LocationContext | None = None) -> list[ProductCandidateRaw]:
        # TODO: Inspect Watsons website/API and respect terms before implementing scraping.
        raise AdapterNotImplementedError("Watsons real adapter is not implemented yet.")

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons real adapter is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Watsons real adapter is not implemented yet.")
