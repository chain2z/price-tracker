import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, Plus, RotateCcw, Search, ShoppingBag, Trash2 } from "lucide-react";
import { useMemo, useRef, useState, type CSSProperties } from "react";
import { addToWatchlist, clearSearchCache, searchProductsMultiStream } from "../lib/api";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate, SearchResponse, StoreSlug } from "../lib/types";
import ProductCard from "../components/ProductCard";
import ProductCardSkeleton from "../components/ProductCardSkeleton";
import ProductResultTable from "../components/ProductResultTable";
import StoreFilter, { storeOptions } from "../components/StoreFilter";
import StoreStatusBadge from "../components/StoreStatusBadge";
import TargetPriceDialog from "../components/TargetPriceDialog";
import { useUiStore } from "../stores/uiStore";

interface SearchItem {
  id: string;
  query: string;
}

type CardSortMode = "recommended" | "price_asc" | "price_desc" | "discount_desc" | "name_asc";

const allStoreSlugs = storeOptions.map((store) => store.slug);
const newItemId = () => (crypto.randomUUID ? crypto.randomUUID() : `item-${Date.now()}-${Math.random().toString(16).slice(2)}`);
const shopeeShopIds: Partial<Record<StoreSlug, string>> = {
  lotus: "144046792",
  watsons: "31092295",
  bigc: "26978286",
  tops: "872355910",
  konvy: "70998059"
};
const shopeeShopSearchUrl = (storeSlug: StoreSlug, query: string) => {
  const shopId = shopeeShopIds[storeSlug];
  if (!shopId) return "";
  return `https://shopee.co.th/search?keyword=${encodeURIComponent(query.trim())}&shop=${shopId}`;
};

function emptyStoreMap(stores: StoreSlug[]) {
  return Object.fromEntries(stores.map((slug) => [slug, []])) as unknown as Record<StoreSlug, ProductCandidate[]>;
}

function emptyStatusMap(stores: StoreSlug[], status = "loading") {
  return Object.fromEntries(stores.map((slug) => [slug, { status }])) as unknown as SearchResponse["storeStatuses"];
}

function itemResponse(item: SearchItem, stores: StoreSlug[], status = "loading"): SearchResponse {
  return {
    sessionId: 0,
    query: item.query,
    resultsByStore: emptyStoreMap(stores),
    storeStatuses: emptyStatusMap(stores, status),
    storeSearchUrls: {}
  };
}

function cardPrice(candidate: ProductCandidate) {
  return candidate.currentPrice > 0 ? candidate.currentPrice : Number.POSITIVE_INFINITY;
}

function cardDiscount(candidate: ProductCandidate) {
  const original = candidate.originalPrice;
  const current = candidate.currentPrice;
  if (!original || !current || current <= 0 || original <= current) return 0;
  return (original - current) / original;
}

function sortStoreCandidates(candidates: ProductCandidate[], sortMode: CardSortMode) {
  if (sortMode === "recommended") return candidates;
  return [...candidates].sort((left, right) => {
    if (sortMode === "price_asc") {
      return cardPrice(left) - cardPrice(right) || right.matchScore - left.matchScore;
    }
    if (sortMode === "price_desc") {
      return cardPrice(right) - cardPrice(left) || right.matchScore - left.matchScore;
    }
    if (sortMode === "discount_desc") {
      return cardDiscount(right) - cardDiscount(left) || right.matchScore - left.matchScore;
    }
    return left.title.localeCompare(right.title, undefined, { sensitivity: "base" }) || right.matchScore - left.matchScore;
  });
}

export default function SearchPage() {
  const queryClient = useQueryClient();
  const [searchItems, setSearchItems] = useState<SearchItem[]>([{ id: newItemId(), query: "กันแดดบิโอเร 50g" }]);
  const [searchedItems, setSearchedItems] = useState<SearchItem[]>([]);
  const [activeItemId, setActiveItemId] = useState<"all" | string>("all");
  const [searchStores, setSearchStores] = useState<StoreSlug[]>(allStoreSlugs);
  const [displayStores, setDisplayStores] = useState<StoreSlug[]>(allStoreSlugs);
  const [topK, setTopK] = useState(3);
  const [cardSortMode, setCardSortMode] = useState<CardSortMode>("recommended");
  const [resultsByItem, setResultsByItem] = useState<Record<string, SearchResponse>>({});
  const [selectedCandidate, setSelectedCandidate] = useState<ProductCandidate | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);
  const { viewMode, setViewMode, showToast } = useUiStore();

  const addSearchItem = () => {
    setSearchItems((items) => [...items, { id: newItemId(), query: "" }]);
  };

  const updateSearchItem = (id: string, query: string) => {
    setSearchItems((items) => items.map((item) => (item.id === id ? { ...item, query } : item)));
  };

  const removeSearchItem = (id: string) => {
    setSearchItems((items) => (items.length === 1 ? items : items.filter((item) => item.id !== id)));
  };

  const searchMutation = useMutation({
    mutationFn: async () => {
      const items = searchItems.map((item) => ({ ...item, query: item.query.trim() })).filter((item) => item.query);
      if (items.length === 0) {
        showToast("กรุณาเลือกอย่างน้อย 1 รายการ", "error");
        return {};
      }
      if (searchStores.length === 0) {
        showToast("กรุณาเลือกอย่างน้อย 1 ร้านค้า", "error");
        return {};
      }

      searchAbortRef.current?.abort();
      const controller = new AbortController();
      searchAbortRef.current = controller;
      setSearchedItems(items);
      setActiveItemId("all");
      setResultsByItem(Object.fromEntries(items.map((item) => [item.id, itemResponse(item, searchStores)])));

      return await searchProductsMultiStream(
        { items: items.map((item) => ({ itemId: item.id, query: item.query })), stores: searchStores, topK },
        (event) => {
          if (event.type === "multi_start") {
            setResultsByItem((current) => {
              const next = { ...current };
              for (const item of event.items) {
                next[item.itemId] = {
                  sessionId: item.sessionId,
                  query: decodeURIComponent(item.query),
                  resultsByStore: item.resultsByStore,
                  storeStatuses: item.storeStatuses,
                  storeSearchUrls: item.storeSearchUrls
                };
              }
              return next;
            });
            return;
          }
          if (event.type === "multi_store_result") {
            setResultsByItem((current) => {
              const fallback = items.find((item) => item.id === event.itemId) ?? { id: event.itemId, query: "" };
              const currentResponse = current[event.itemId] ?? itemResponse(fallback, searchStores);
              return {
                ...current,
                [event.itemId]: {
                  ...currentResponse,
                  resultsByStore: {
                    ...currentResponse.resultsByStore,
                    [event.storeSlug]: event.results
                  },
                  storeStatuses: {
                    ...currentResponse.storeStatuses,
                    [event.storeSlug]: event.status
                  }
                }
              };
            });
            return;
          }
          if (event.type === "multi_item_done") {
            setResultsByItem((current) => ({ ...current, [event.itemId]: event.response }));
            return;
          }
          setResultsByItem(event.responses);
        },
        controller.signal
      );
    },
    onSuccess: (responses) => {
      if (Object.keys(responses).length > 0) setResultsByItem(responses);
    },
    onError: (error) => {
      if (error instanceof DOMException && error.name === "AbortError") return;
      showToast("ค้นหาไม่สำเร็จ กรุณาตรวจสอบว่า backend เปิดอยู่", "error");
    }
  });

  const clearCacheMutation = useMutation({
    mutationFn: clearSearchCache,
    onSuccess: (payload) => showToast(`ล้างแคชแล้ว ${payload.cleared} รายการ`, "success"),
    onError: () => showToast("ล้างแคชค้นหาไม่สำเร็จ", "error")
  });

  const addMutation = useMutation({
    mutationFn: (targetPrice: number | null) =>
      addToWatchlist({
        candidateId: selectedCandidate?.id ?? 0,
        targetPrice,
        notifyWhenBelowTarget: true
      }),
    onSuccess: () => {
      setSelectedCandidate(null);
      queryClient.invalidateQueries({ queryKey: ["watchlist"] });
      showToast("บันทึกเข้ารายการติดตามแล้ว", "success");
    }
  });

  const visibleItemIds = useMemo(() => {
    if (activeItemId === "all") return searchedItems.map((item) => item.id);
    return [activeItemId];
  }, [activeItemId, searchedItems]);

  const result = useMemo<SearchResponse | null>(() => {
    const responses = visibleItemIds.map((id) => resultsByItem[id]).filter(Boolean);
    if (responses.length === 0) return null;
    if (responses.length === 1) return responses[0];

    const resultsByStore = emptyStoreMap(allStoreSlugs);
    const storeStatuses = emptyStatusMap(allStoreSlugs, "not_searched");
    for (const slug of allStoreSlugs) {
      const statuses = responses.map((response) => response.storeStatuses[slug]).filter(Boolean);
      resultsByStore[slug] = responses.flatMap((response) => response.resultsByStore[slug] ?? []);
      if (statuses.some((status) => status.status === "loading")) storeStatuses[slug] = { status: "loading" };
      else if (resultsByStore[slug].length > 0 || statuses.some((status) => status.status === "success")) storeStatuses[slug] = { status: "success" };
      else if (statuses.length > 0 && statuses.every((status) => status.status === "no_products_found")) {
        storeStatuses[slug] = statuses[0];
      } else {
        storeStatuses[slug] = statuses.find((status) => status.status !== "success") ?? { status: "not_searched", message: "ยังไม่ได้ค้นหา" };
      }
    }

    return {
      sessionId: 0,
      query: "รายการค้นหาทั้งหมด",
      resultsByStore,
      storeStatuses,
      storeSearchUrls: {}
    };
  }, [activeItemId, resultsByItem, visibleItemIds]);

  const allCandidates = useMemo(() => {
    if (!result) return [];
    const visibleStores = new Set(displayStores);
    return Object.values(result.resultsByStore).flat().filter((candidate) => visibleStores.has(candidate.storeSlug));
  }, [displayStores, result]);

  const sortedResultsByStore = useMemo(() => {
    if (!result) return emptyStoreMap(allStoreSlugs);
    return Object.fromEntries(
      allStoreSlugs.map((slug) => [slug, sortStoreCandidates(result.resultsByStore[slug] ?? [], cardSortMode)])
    ) as unknown as Record<StoreSlug, ProductCandidate[]>;
  }, [cardSortMode, result]);

  const maxCardRows = useMemo(() => {
    let max = 0;
    for (const slug of displayStores) {
      const length = sortedResultsByStore[slug]?.length ?? 0;
      if (length > max) max = length;
    }
    // At least one row so the empty-state message gets a slot.
    return Math.max(max, 1);
  }, [displayStores, sortedResultsByStore]);

  const activeShopeeQuery = useMemo(() => {
    const selectedItem = searchedItems.find((item) => item.id === activeItemId);
    if (selectedItem) return selectedItem.query;
    if (searchedItems.length === 1) return searchedItems[0].query;
    return "";
  }, [activeItemId, searchedItems]);

  const storeGridStyle = {
    "--store-columns": Math.max(displayStores.length, 1),
    // header row + one row per card slot; subgrid uses these to equalize heights across columns.
    "--store-rows": maxCardRows + 1
  } as CSSProperties;
  const storeLabel = (slug: StoreSlug) => slug === "lotus" ? "Lotus's" : slug === "watsons" ? "Watsons" : slug === "bigc" ? "Big C" : slug === "tops" ? "Tops" : "Konvy";
  const storeEmptyMessage = (slug: StoreSlug) => {
    const status = result?.storeStatuses[slug];
    if (!status) return "ร้านนี้ไม่ได้ถูกค้นหาในรอบนี้";
    if (status.status === "loading") return "กำลังโหลดสินค้าจากร้านนี้";
    if (status.status === "no_products_found") return status.message ?? "ไม่พบสินค้าที่ตรงกับคำค้นหาในร้านนี้";
    if (status.status === "adapter_blocked") return status.message ?? "ร้านค้าปฏิเสธหรือบล็อกการค้นหา";
    if (status.status === "timeout") return status.message ?? "ร้านค้านี้ตอบช้าเกินเวลาที่กำหนด";
    if (status.status && status.status !== "success") return status.message ?? "ยังไม่มีข้อมูลจากร้านค้านี้";
    return "ไม่พบสินค้าที่ตรงกับคำค้นหา";
  };

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>ค้นหาสินค้า</h2>
          <p>เปรียบเทียบสินค้าที่ใกล้เคียงจาก Lotus's, Watsons, Big C, Tops และ Konvy</p>
        </div>
        <div className="segmented">
          <button className={viewMode === "card" ? "active" : ""} onClick={() => setViewMode("card")}>มุมมองการ์ด</button>
          <button className={viewMode === "table" ? "active" : ""} onClick={() => setViewMode("table")}>มุมมองตาราง</button>
        </div>
      </header>

      <div className="multi-search-panel">
        <div className="multi-search-header">
          <div className="field top-k-field">
            <label>จำนวนที่แสดง</label>
            <select value={topK} onChange={(event) => setTopK(Number(event.target.value))}>
              {[1, 2, 3, 5, 8, 10].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </select>
          </div>
          <button className="secondary-button" type="button" onClick={addSearchItem}>
            <Plus size={18} />
            เพิ่มรายการ
          </button>
          <button className="primary-button" type="button" onClick={() => searchMutation.mutate()} disabled={searchMutation.isPending}>
            <Search size={18} />
            {searchMutation.isPending ? "กำลังค้นหา" : "ค้นหา"}
          </button>
          <button className="secondary-button" type="button" onClick={() => clearCacheMutation.mutate()} disabled={clearCacheMutation.isPending} title="ล้างแคชค้นหา">
            <RotateCcw size={18} />
            {clearCacheMutation.isPending ? "กำลังล้าง" : "ล้างแคช"}
          </button>
        </div>
        <div className="multi-search-list">
          {searchItems.map((item, index) => (
            <div className="multi-search-row" key={item.id}>
              <span>{index + 1}</span>
              <input
                value={item.query}
                onChange={(event) => updateSearchItem(item.id, event.target.value)}
                onKeyDown={(event) => event.key === "Enter" && searchMutation.mutate()}
                placeholder="พิมพ์ชื่อสินค้า เช่น กันแดดบิโอเร 50g"
              />
              <button
                className="mini-icon-button"
                type="button"
                onClick={() => removeSearchItem(item.id)}
                disabled={searchItems.length === 1}
                title="ลบรายการ"
              >
                <Trash2 size={15} />
              </button>
            </div>
          ))}
        </div>
      </div>

      <div className="filter-stack">
        <StoreFilter
          selected={searchStores}
          onChange={setSearchStores}
          label="ร้านที่จะค้นหา"
          note="ร้านที่ไม่ติ๊กจะไม่ถูกค้นหาและไม่ต้องรอผลลัพธ์"
        />
        <StoreFilter
          selected={displayStores}
          onChange={setDisplayStores}
          label="ร้านที่จะแสดงผล"
          note="ควบคุมเฉพาะร้านที่จะแสดงในผลลัพธ์เท่านั้น"
        />
      </div>

      {searchedItems.length > 0 && (
        <div className="item-filter-row">
          <button className={activeItemId === "all" ? "active" : ""} onClick={() => setActiveItemId("all")}>
            ทุกรายการ
          </button>
          {searchedItems.map((item) => (
            <button key={item.id} className={activeItemId === item.id ? "active" : ""} onClick={() => setActiveItemId(item.id)}>
              {item.query}
            </button>
          ))}
        </div>
      )}

      <div className="section-title">
        <h3>ผลลัพธ์ที่ใกล้เคียงที่สุด</h3>
        <div className="section-title-actions">
          <span>{allCandidates.length} รายการ</span>
          {viewMode === "card" && result && (
            <label className="card-sort-control">
              เรียงการ์ด
              <select value={cardSortMode} onChange={(event) => setCardSortMode(event.target.value as CardSortMode)}>
                <option value="recommended">แนะนำ</option>
                <option value="price_asc">ราคา: ต่ำไปสูง</option>
                <option value="price_desc">ราคา: สูงไปต่ำ</option>
                <option value="discount_desc">ส่วนลดมากที่สุด</option>
                <option value="name_asc">ชื่อ: ก-ฮ</option>
              </select>
            </label>
          )}
        </div>
      </div>

      {result && (
        <div className="store-status-row">
          {displayStores.map((slug) => (
            <StoreStatusBadge
              key={slug}
              status={result.storeStatuses[slug] ?? { status: "not_searched", message: "ยังไม่ได้ค้นหา" }}
            />
          ))}
        </div>
      )}

      {!result && <div className="empty-state">เริ่มค้นหาเพื่อดูสินค้าจากร้านค้าจริง</div>}

      {viewMode === "table" && result && (allCandidates.length > 0 || displayStores.some((slug) => result.storeStatuses[slug]?.status === "loading")) && (
        <ProductResultTable
          candidates={allCandidates}
          onWatch={setSelectedCandidate}
          skeletonRows={displayStores.reduce((sum, slug) => sum + (result.storeStatuses[slug]?.status === "loading" ? topK : 0), 0)}
        />
      )}

      {viewMode === "card" && result && (
        <div className="store-result-grid" style={storeGridStyle}>
          {displayStores.map((slug) => (
            <div key={slug} className="store-column">
              <div className="store-column-header">
                <h4>{storeLabel(slug)}</h4>
                <div className="store-column-actions">
                  {result.storeSearchUrls[slug] && (
                    <button
                      className="store-query-button"
                      type="button"
                      title={result.storeSearchUrls[slug]}
                      onClick={() => openExternal(result.storeSearchUrls[slug] ?? "")}
                    >
                      <ExternalLink size={15} />
                      หน้าค้นหา
                    </button>
                  )}
                  {activeShopeeQuery && shopeeShopIds[slug] && (
                    <button
                      className="store-query-button shopee-query-button"
                      type="button"
                      title={`ค้นหา ${storeLabel(slug)} บน Shopee ด้วยคำว่า ${activeShopeeQuery}`}
                      onClick={() => openExternal(shopeeShopSearchUrl(slug, activeShopeeQuery))}
                    >
                      <ShoppingBag size={15} />
                      Shopee
                    </button>
                  )}
                </div>
              </div>
              {(sortedResultsByStore[slug] ?? []).map((candidate) => (
                <ProductCard key={`${candidate.storeSlug}-${candidate.id}-${candidate.productUrl}`} candidate={candidate} onWatch={setSelectedCandidate} />
              ))}
              {(sortedResultsByStore[slug] ?? []).length === 0 && result.storeStatuses[slug]?.status === "loading" && (
                Array.from({ length: topK }).map((_, index) => (
                  <ProductCardSkeleton key={`${slug}-skeleton-${index}`} />
                ))
              )}
              {(sortedResultsByStore[slug] ?? []).length === 0 && result.storeStatuses[slug]?.status !== "loading" && (
                <div className="store-column-message">
                  <span>{storeEmptyMessage(slug)}</span>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      {selectedCandidate && (
        <TargetPriceDialog
          candidate={selectedCandidate}
          onCancel={() => setSelectedCandidate(null)}
          onSave={(target) => addMutation.mutate(target)}
        />
      )}
    </section>
  );
}
