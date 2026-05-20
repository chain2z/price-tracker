export type StoreSlug = "lotus" | "watsons" | "bigc" | "tops" | "konvy";
export type ViewMode = "card" | "table";

export interface ProductCandidate {
  id: number;
  storeSlug: StoreSlug;
  storeName: string;
  title: string;
  brand?: string | null;
  sizeText?: string | null;
  productUrl: string;
  imageUrl?: string | null;
  currentPrice: number;
  originalPrice?: number | null;
  promotionPrice?: number | null;
  memberPrice?: number | null;
  discountText?: string | null;
  deliveryFee?: number | null;
  deliveryFeeStatus: "available" | "unknown" | "not_supported";
  availability: "in_stock" | "out_of_stock" | "unknown";
  matchScore: number;
  matchReason: string;
  fetchedAt: string;
}

export interface SearchResponse {
  sessionId: number;
  query: string;
  resultsByStore: Record<StoreSlug, ProductCandidate[]>;
  storeStatuses: Record<StoreSlug, { status: string; message?: string | null }>;
  storeSearchUrls: Partial<Record<StoreSlug, string>>;
}

export type SearchStreamEvent =
  | SearchResponse & { type: "start" }
  | {
      type: "store_result";
      storeSlug: StoreSlug;
      results: ProductCandidate[];
      status: { status: string; message?: string | null };
    }
  | { type: "done"; response: SearchResponse };

export interface MultiSearchStartItem {
  itemId: string;
  query: string;
  sessionId: number;
  resultsByStore: Record<StoreSlug, ProductCandidate[]>;
  storeStatuses: Record<StoreSlug, { status: string; message?: string | null }>;
  storeSearchUrls: Partial<Record<StoreSlug, string>>;
}

export type MultiSearchStreamEvent =
  | { type: "multi_start"; items: MultiSearchStartItem[] }
  | {
      type: "multi_store_result";
      itemId: string;
      storeSlug: StoreSlug;
      results: ProductCandidate[];
      status: { status: string; message?: string | null };
    }
  | { type: "multi_item_done"; itemId: string; response: SearchResponse }
  | { type: "multi_done"; responses: Record<string, SearchResponse> };

export interface WatchlistItem {
  id: number;
  collectionId?: number | null;
  collectionName?: string | null;
  tagIds: number[];
  tags: WatchlistTag[];
  displayName: string;
  userQuery: string;
  storeSlug: StoreSlug;
  storeName: string;
  productTitle: string;
  productUrl: string;
  imageUrl?: string | null;
  brand?: string | null;
  sizeText?: string | null;
  targetPrice?: number | null;
  notifyWhenBelowTarget: boolean;
  isActive: boolean;
  latestPrice?: number | null;
  latestAvailability?: string | null;
  latestFetchedAt?: string | null;
  belowTarget: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface WatchlistTag {
  id: number;
  name: string;
  color: string;
  isSystem: boolean;
  storeSlug?: StoreSlug | null;
}

export interface WatchlistCollection {
  id: number;
  name: string;
  color: string;
  isSystem: boolean;
  storeSlug?: StoreSlug | null;
  itemCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface PriceSnapshot {
  id: number;
  watchedProductId: number;
  storeSlug: StoreSlug;
  productUrl: string;
  price: number;
  originalPrice?: number | null;
  promotionPrice?: number | null;
  memberPrice?: number | null;
  deliveryFee?: number | null;
  availability: string;
  discountText?: string | null;
  fetchedAt: string;
}

export interface NotificationMessage {
  watchedProductId: number;
  title: string;
  message: string;
  price: number;
  targetPrice: number;
}

export interface RefreshResponse {
  refreshedCount: number;
  notifications: NotificationMessage[];
}

export interface AppSettings {
  refreshIntervalHours: string;
  defaultViewMode: ViewMode | string;
  maxCandidatesPerStore: string;
  searchCacheTtlMinutes: string;
  useApproximateLocation: string;
  province: string;
  postalCode: string;
  locationNote: string;
  enabledStores: string;
}

export interface StoreInfo {
  id: number;
  name: string;
  slug: StoreSlug;
  baseUrl: string;
  enabled: boolean;
  adapterStatus: string;
  lastCheckedAt?: string | null;
}
