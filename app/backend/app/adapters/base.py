from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from app.utils.time import utc_now


class AdapterNotImplementedError(Exception):
    """Raised by real adapters until a store-specific scraper is implemented."""


@dataclass
class LocationContext:
    use_approximate_location: bool = False
    province: str | None = None
    postal_code: str | None = None
    location_note: str | None = None


@dataclass
class ProductCandidateRaw:
    store_slug: str
    store_name: str
    title: str
    product_url: str
    current_price: float
    brand: str | None = None
    size_text: str | None = None
    image_url: str | None = None
    original_price: float | None = None
    promotion_price: float | None = None
    member_price: float | None = None
    discount_text: str | None = None
    delivery_fee: float | None = None
    delivery_fee_status: str = "unknown"
    availability: str = "unknown"
    category: str | None = None
    fetched_at: datetime = field(default_factory=utc_now)
    raw_payload: dict[str, Any] = field(default_factory=dict)


class StoreAdapter(ABC):
    slug: str
    name: str

    @abstractmethod
    async def search_products(
        self,
        query: str,
        category: str | None = None,
        location: LocationContext | None = None,
        limit: int | None = None,
    ) -> list[ProductCandidateRaw]:
        raise NotImplementedError

    @abstractmethod
    async def fetch_product_detail(
        self,
        product_url: str,
        location: LocationContext | None = None,
    ) -> ProductCandidateRaw | None:
        raise NotImplementedError

    @abstractmethod
    async def fetch_price(
        self,
        product_url: str,
        location: LocationContext | None = None,
    ) -> ProductCandidateRaw | None:
        raise NotImplementedError
