import type {
  AppSettings,
  MultiSearchStreamEvent,
  PriceSnapshot,
  ProductCandidate,
  RefreshResponse,
  SearchResponse,
  SearchStreamEvent,
  StoreInfo,
  StoreSlug,
  WatchlistCollection,
  WatchlistItem
} from "./types";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

function jsonBody(value: unknown): string {
  return JSON.stringify(value).replace(/[\u007f-\uffff]/g, (char) => `\\u${char.charCodeAt(0).toString(16).padStart(4, "0")}`);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {})
    },
    ...init
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "เกิดข้อผิดพลาดจากเซิร์ฟเวอร์");
  }
  return response.json() as Promise<T>;
}

export function searchProducts(input: { query: string; category?: string; stores: StoreSlug[]; topK?: number }) {
  return request<SearchResponse>("/api/search", {
    method: "POST",
    body: jsonBody({ ...input, query: encodeURIComponent(input.query) })
  });
}

export async function searchProductsStream(
  input: { query: string; category?: string; stores: StoreSlug[]; topK?: number },
  onEvent: (event: SearchStreamEvent) => void,
  signal?: AbortSignal
) {
  const response = await fetch(`${API_BASE}/api/search/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: jsonBody({ ...input, query: encodeURIComponent(input.query) }),
    signal
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "Search failed");
  }
  if (!response.body) throw new Error("Search stream is not available");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResponse: SearchResponse | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      const event = JSON.parse(trimmed) as SearchStreamEvent;
      onEvent(event);
      if (event.type === "done") finalResponse = event.response;
    }
  }

  const trailing = buffer.trim();
  if (trailing) {
    const event = JSON.parse(trailing) as SearchStreamEvent;
    onEvent(event);
    if (event.type === "done") finalResponse = event.response;
  }

  if (!finalResponse) throw new Error("Search stream ended before completion");
  return finalResponse;
}

export async function searchProductsMultiStream(
  input: { items: Array<{ itemId: string; query: string }>; category?: string; stores: StoreSlug[]; topK?: number },
  onEvent: (event: MultiSearchStreamEvent) => void,
  signal?: AbortSignal
) {
  const response = await fetch(`${API_BASE}/api/search/multi/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: jsonBody({
      ...input,
      items: input.items.map((item) => ({ ...item, query: encodeURIComponent(item.query) }))
    }),
    signal
  });
  if (!response.ok) {
    const detail = await response.text();
    throw new Error(detail || "Multi-search failed");
  }
  if (!response.body) throw new Error("Multi-search stream is not available");

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalResponses: Record<string, SearchResponse> | null = null;

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() ?? "";
    for (const line of lines) {
      const trimmed = line.trim();
      if (!trimmed) continue;
      const event = JSON.parse(trimmed) as MultiSearchStreamEvent;
      onEvent(event);
      if (event.type === "multi_done") finalResponses = event.responses;
    }
  }

  const trailing = buffer.trim();
  if (trailing) {
    const event = JSON.parse(trailing) as MultiSearchStreamEvent;
    onEvent(event);
    if (event.type === "multi_done") finalResponses = event.responses;
  }

  if (!finalResponses) throw new Error("Multi-search stream ended before completion");
  return finalResponses;
}

export function clearSearchCache() {
  return request<{ ok: boolean; cleared: number }>("/api/search/cache/clear", { method: "POST" });
}

export function getWatchlist() {
  return request<WatchlistItem[]>("/api/watchlist");
}

export function addToWatchlist(input: { candidateId: number; targetPrice?: number | null; notifyWhenBelowTarget: boolean; collectionId?: number | null; tagIds?: number[] }) {
  return request<WatchlistItem>("/api/watchlist", {
    method: "POST",
    body: jsonBody(input)
  });
}

export function updateWatchlistItem(id: number, input: { targetPrice?: number | null; notifyWhenBelowTarget?: boolean; isActive?: boolean; collectionId?: number | null; tagIds?: number[] }) {
  return request<WatchlistItem>(`/api/watchlist/${id}`, {
    method: "PATCH",
    body: jsonBody(input)
  });
}

export function getWatchlistCollections() {
  return request<WatchlistCollection[]>("/api/watchlist/collections");
}

export function createWatchlistCollection(input: { name: string; color?: string }) {
  return request<WatchlistCollection>("/api/watchlist/collections", {
    method: "POST",
    body: jsonBody(input)
  });
}

export function updateWatchlistCollection(id: number, input: { name?: string; color?: string }) {
  return request<WatchlistCollection>(`/api/watchlist/collections/${id}`, {
    method: "PATCH",
    body: jsonBody(input)
  });
}

export function deleteWatchlistCollection(id: number) {
  return request<{ ok: boolean }>(`/api/watchlist/collections/${id}`, { method: "DELETE" });
}

export function deleteWatchlistItem(id: number) {
  return request<{ ok: boolean }>(`/api/watchlist/${id}`, { method: "DELETE" });
}

export function refreshWatchlist() {
  return request<RefreshResponse>("/api/watchlist/refresh", { method: "POST" });
}

export function previewWatchlistUrl(url: string) {
  return request<ProductCandidate>("/api/watchlist/preview-url", {
    method: "POST",
    body: jsonBody({ url })
  });
}

export function addWatchlistByUrl(input: { url: string; targetPrice: number | null; notifyWhenBelowTarget: boolean }) {
  return request<WatchlistItem>("/api/watchlist/add-by-url", {
    method: "POST",
    body: jsonBody(input)
  });
}

export function getPriceHistory(id: number) {
  return request<PriceSnapshot[]>(`/api/watchlist/${id}/price-history`);
}

export function getSettings() {
  return request<AppSettings>("/api/settings");
}

export function updateSettings(settings: Partial<AppSettings>) {
  return request<AppSettings>("/api/settings", {
    method: "PATCH",
    body: jsonBody({ settings })
  });
}

export function getStores() {
  return request<StoreInfo[]>("/api/stores");
}
