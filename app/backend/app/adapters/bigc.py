from urllib.parse import quote_plus

import httpx

from app.adapters.base import AdapterNotImplementedError, LocationContext, ProductCandidateRaw, StoreAdapter


class BigCAdapter(StoreAdapter):
    slug = "bigc"
    name = "Big C Thailand"

    async def _probe_search_access(self, query: str) -> None:
        url = f"https://www.bigc.co.th/search?q={quote_plus(query)}"
        headers = {"User-Agent": "Mozilla/5.0 PriceTracker/0.1"}
        async with httpx.AsyncClient(headers=headers, timeout=10.0, verify=False, follow_redirects=True) as client:
            response = await client.get(url)
        if response.status_code in {401, 403, 429} or "Just a moment" in response.text or "cloudflare" in response.text.lower():
            raise AdapterNotImplementedError("Big C blocks normal server-side search requests, so the app is using mock fallback data.")
        raise AdapterNotImplementedError("Big C returned a page shape that needs a store-specific parser before prices can be trusted.")

    async def search_products(self, query: str, category: str | None = None, location: LocationContext | None = None) -> list[ProductCandidateRaw]:
        await self._probe_search_access(query)
        return []

    async def fetch_product_detail(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C product detail parsing is not implemented yet.")

    async def fetch_price(self, product_url: str, location: LocationContext | None = None) -> ProductCandidateRaw | None:
        raise AdapterNotImplementedError("Big C price parsing is not implemented yet.")
