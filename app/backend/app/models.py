from datetime import datetime
from typing import Optional
from sqlmodel import Field, SQLModel

from app.utils.time import utc_now


class TimestampMixin(SQLModel):
    created_at: datetime = Field(default_factory=utc_now, nullable=False)
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)


class Store(TimestampMixin, table=True):
    __tablename__ = "stores"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str
    slug: str = Field(index=True, unique=True)
    base_url: str
    enabled: bool = True
    adapter_status: str = "mock"
    last_checked_at: Optional[datetime] = None


class SearchSession(SQLModel, table=True):
    __tablename__ = "search_sessions"

    id: Optional[int] = Field(default=None, primary_key=True)
    query: str
    normalized_query: str = Field(index=True)
    category: Optional[str] = None
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class ProductCandidate(SQLModel, table=True):
    __tablename__ = "product_candidates"

    id: Optional[int] = Field(default=None, primary_key=True)
    search_session_id: int = Field(index=True)
    store_slug: str = Field(index=True)
    title: str
    normalized_title: str
    brand: Optional[str] = None
    size_text: Optional[str] = None
    size_value: Optional[float] = None
    size_unit: Optional[str] = None
    product_url: str
    image_url: Optional[str] = None
    current_price: float
    original_price: Optional[float] = None
    promotion_price: Optional[float] = None
    member_price: Optional[float] = None
    discount_text: Optional[str] = None
    delivery_fee: Optional[float] = None
    delivery_fee_status: str = "unknown"
    availability: str = "unknown"
    match_score: float = 0
    match_reason: str = ""
    raw_payload_json: str = "{}"
    fetched_at: datetime = Field(default_factory=utc_now, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class WatchedProduct(TimestampMixin, table=True):
    __tablename__ = "watched_products"

    id: Optional[int] = Field(default=None, primary_key=True)
    collection_id: Optional[int] = Field(default=None, foreign_key="watchlist_collections.id", index=True)
    display_name: str
    user_query: str
    store_slug: str = Field(index=True)
    product_title: str
    product_url: str
    image_url: Optional[str] = None
    brand: Optional[str] = None
    size_text: Optional[str] = None
    target_price: Optional[float] = None
    notify_when_below_target: bool = True
    is_active: bool = True


class WatchlistCollection(TimestampMixin, table=True):
    __tablename__ = "watchlist_collections"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(index=True, unique=True)
    color: str = "#0f766e"
    is_system: bool = Field(default=False, nullable=False)
    store_slug: Optional[str] = Field(default=None, index=True)


class WatchlistItemTag(SQLModel, table=True):
    __tablename__ = "watchlist_item_tags"

    watched_product_id: int = Field(foreign_key="watched_products.id", primary_key=True)
    collection_id: int = Field(foreign_key="watchlist_collections.id", primary_key=True)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class PriceSnapshot(SQLModel, table=True):
    __tablename__ = "price_snapshots"

    id: Optional[int] = Field(default=None, primary_key=True)
    watched_product_id: int = Field(index=True)
    store_slug: str = Field(index=True)
    product_url: str
    price: float
    original_price: Optional[float] = None
    promotion_price: Optional[float] = None
    member_price: Optional[float] = None
    delivery_fee: Optional[float] = None
    availability: str = "unknown"
    discount_text: Optional[str] = None
    fetched_at: datetime = Field(default_factory=utc_now, nullable=False)
    created_at: datetime = Field(default_factory=utc_now, nullable=False)


class Setting(SQLModel, table=True):
    __tablename__ = "settings"

    id: Optional[int] = Field(default=None, primary_key=True)
    key: str = Field(index=True, unique=True)
    value: str
    updated_at: datetime = Field(default_factory=utc_now, nullable=False)
