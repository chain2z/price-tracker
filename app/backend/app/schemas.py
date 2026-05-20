from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


DeliveryFeeStatus = Literal["available", "unknown", "not_supported"]
Availability = Literal["in_stock", "out_of_stock", "unknown"]


class ProductCandidateOut(BaseModel):
    id: int
    storeSlug: str
    storeName: str
    title: str
    brand: Optional[str] = None
    sizeText: Optional[str] = None
    productUrl: str
    imageUrl: Optional[str] = None
    currentPrice: float
    originalPrice: Optional[float] = None
    promotionPrice: Optional[float] = None
    memberPrice: Optional[float] = None
    discountText: Optional[str] = None
    deliveryFee: Optional[float] = None
    deliveryFeeStatus: DeliveryFeeStatus = "unknown"
    availability: Availability = "unknown"
    matchScore: float
    matchReason: str
    fetchedAt: datetime


class StoreStatus(BaseModel):
    status: str
    message: Optional[str] = None


class SearchRequest(BaseModel):
    query: str
    category: Optional[Literal["skincare", "groceries"]] = None
    stores: list[str] = ["lotus", "watsons", "bigc", "tops", "konvy"]
    topK: int = Field(default=3, ge=1, le=10)


class MultiSearchItem(BaseModel):
    itemId: str = Field(min_length=1, max_length=64)
    query: str = Field(min_length=1)


class MultiSearchRequest(BaseModel):
    items: list[MultiSearchItem] = Field(min_length=1, max_length=25)
    category: Optional[Literal["skincare", "groceries"]] = None
    stores: list[str] = ["lotus", "watsons", "bigc", "tops", "konvy"]
    topK: int = Field(default=3, ge=1, le=10)


class SearchResponse(BaseModel):
    sessionId: int
    query: str
    resultsByStore: dict[str, list[ProductCandidateOut]]
    storeStatuses: dict[str, StoreStatus]
    storeSearchUrls: dict[str, str] = Field(default_factory=dict)


class AddWatchlistRequest(BaseModel):
    candidateId: int
    targetPrice: Optional[float] = None
    notifyWhenBelowTarget: bool = True
    collectionId: Optional[int] = None
    tagIds: list[int] = Field(default_factory=list)


class PreviewByUrlRequest(BaseModel):
    url: str = Field(min_length=1)


class AddByUrlRequest(BaseModel):
    url: str = Field(min_length=1)
    targetPrice: Optional[float] = None
    notifyWhenBelowTarget: bool = True
    collectionId: Optional[int] = None
    tagIds: list[int] = Field(default_factory=list)


class UpdateWatchlistRequest(BaseModel):
    targetPrice: Optional[float] = None
    notifyWhenBelowTarget: Optional[bool] = None
    isActive: Optional[bool] = None
    collectionId: Optional[int] = None
    tagIds: Optional[list[int]] = None


class WatchlistCollectionOut(BaseModel):
    id: int
    name: str
    color: str
    isSystem: bool = False
    storeSlug: Optional[str] = None
    itemCount: int = 0
    createdAt: datetime
    updatedAt: datetime


class CreateWatchlistCollectionRequest(BaseModel):
    name: str = Field(min_length=1, max_length=48)
    color: str = "#0f766e"


class UpdateWatchlistCollectionRequest(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=48)
    color: Optional[str] = None


class WatchlistTagOut(BaseModel):
    id: int
    name: str
    color: str
    isSystem: bool = False
    storeSlug: Optional[str] = None


class WatchlistItemOut(BaseModel):
    id: int
    collectionId: Optional[int] = None
    collectionName: Optional[str] = None
    tagIds: list[int] = Field(default_factory=list)
    tags: list[WatchlistTagOut] = Field(default_factory=list)
    displayName: str
    userQuery: str
    storeSlug: str
    storeName: str
    productTitle: str
    productUrl: str
    imageUrl: Optional[str] = None
    brand: Optional[str] = None
    sizeText: Optional[str] = None
    targetPrice: Optional[float] = None
    notifyWhenBelowTarget: bool
    isActive: bool
    latestPrice: Optional[float] = None
    latestAvailability: Optional[str] = None
    latestFetchedAt: Optional[datetime] = None
    belowTarget: bool = False
    createdAt: datetime
    updatedAt: datetime


class PriceSnapshotOut(BaseModel):
    id: int
    watchedProductId: int
    storeSlug: str
    productUrl: str
    price: float
    originalPrice: Optional[float] = None
    promotionPrice: Optional[float] = None
    memberPrice: Optional[float] = None
    deliveryFee: Optional[float] = None
    availability: str
    discountText: Optional[str] = None
    fetchedAt: datetime


class NotificationOut(BaseModel):
    watchedProductId: int
    title: str
    message: str
    price: float
    targetPrice: float


class RefreshResponse(BaseModel):
    refreshedCount: int
    notifications: list[NotificationOut]


class SettingsOut(BaseModel):
    model_config = ConfigDict(extra="allow")

    refreshIntervalHours: str = "6"
    defaultViewMode: str = "card"
    maxCandidatesPerStore: str = "3"
    searchCacheTtlMinutes: str = "45"
    useApproximateLocation: str = "false"
    province: str = ""
    postalCode: str = ""
    locationNote: str = ""
    enabledStores: str = "lotus,watsons,bigc,tops,konvy"


class UpdateSettingsRequest(BaseModel):
    settings: dict[str, str]


class StoreOut(BaseModel):
    id: int
    name: str
    slug: str
    baseUrl: str
    enabled: bool
    adapterStatus: str
    lastCheckedAt: Optional[datetime] = None
