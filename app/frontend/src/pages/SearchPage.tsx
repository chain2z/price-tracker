import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useMemo, useRef, useState, type CSSProperties } from "react";
import { addToWatchlist, clearSearchCache, searchProductsStream } from "../lib/api";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate, SearchResponse, StoreSlug } from "../lib/types";
import ProductCard from "../components/ProductCard";
import ProductResultTable from "../components/ProductResultTable";
import SearchBar from "../components/SearchBar";
import StoreFilter, { storeOptions } from "../components/StoreFilter";
import StoreStatusBadge from "../components/StoreStatusBadge";
import TargetPriceDialog from "../components/TargetPriceDialog";
import { useUiStore } from "../stores/uiStore";

const allStoreSlugs = storeOptions.map((store) => store.slug);

export default function SearchPage() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("กันแดดบิโอเร 50g");
  const [searchStores, setSearchStores] = useState<StoreSlug[]>(allStoreSlugs);
  const [displayStores, setDisplayStores] = useState<StoreSlug[]>(allStoreSlugs);
  const [topK, setTopK] = useState(3);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<ProductCandidate | null>(null);
  const searchAbortRef = useRef<AbortController | null>(null);
  const { viewMode, setViewMode, showToast } = useUiStore();

  const searchMutation = useMutation({
    mutationFn: async () => {
      searchAbortRef.current?.abort();
      const controller = new AbortController();
      searchAbortRef.current = controller;
      setResult({
        sessionId: 0,
        query,
        resultsByStore: Object.fromEntries(searchStores.map((slug) => [slug, []])) as unknown as SearchResponse["resultsByStore"],
        storeStatuses: Object.fromEntries(searchStores.map((slug) => [slug, { status: "loading", message: "Loading" }])) as unknown as SearchResponse["storeStatuses"],
        storeSearchUrls: {}
      });

      return await searchProductsStream(
        { query, stores: searchStores, topK },
        (event) => {
          if (event.type === "start") {
            setResult({
              sessionId: event.sessionId,
              query: event.query,
              resultsByStore: event.resultsByStore,
              storeStatuses: event.storeStatuses,
              storeSearchUrls: event.storeSearchUrls
            });
            return;
          }
          if (event.type === "store_result") {
            setResult((current) => {
              if (!current) return current;
              return {
                ...current,
                resultsByStore: {
                  ...current.resultsByStore,
                  [event.storeSlug]: event.results
                },
                storeStatuses: {
                  ...current.storeStatuses,
                  [event.storeSlug]: event.status
                }
              };
            });
            return;
          }
          setResult(event.response);
        },
        controller.signal
      );
    },
    onSuccess: setResult,
    onError: (error) => {
      if (error instanceof DOMException && error.name === "AbortError") return;
      showToast("ค้นหาไม่สำเร็จ กรุณาตรวจสอบว่า backend เปิดอยู่", "error");
    }
  });

  const clearCacheMutation = useMutation({
    mutationFn: clearSearchCache,
    onSuccess: (payload) => showToast(`Cleared ${payload.cleared} cached search${payload.cleared === 1 ? "" : "es"}`, "success"),
    onError: () => showToast("Could not clear search cache", "error")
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

  const allCandidates = useMemo(() => {
    if (!result) return [];
    const visibleStores = new Set(displayStores);
    return Object.values(result.resultsByStore).flat().filter((candidate) => visibleStores.has(candidate.storeSlug));
  }, [displayStores, result]);
  const storeGridStyle = { "--store-columns": Math.max(displayStores.length, 1) } as CSSProperties;
  const storeLabel = (slug: StoreSlug) => slug === "lotus" ? "Lotus's" : slug === "watsons" ? "Watsons" : slug === "bigc" ? "Big C" : slug === "tops" ? "Tops" : "Konvy";
  const storeEmptyMessage = (slug: StoreSlug) => {
    const status = result?.storeStatuses[slug];
    if (!status) return "This website was not searched in this run.";
    if (status.status === "loading") return "Loading products from this website.";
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

      <SearchBar
        query={query}
        onQueryChange={setQuery}
        topK={topK}
        onTopKChange={setTopK}
        onSubmit={() => {
          if (searchStores.length === 0) {
            showToast("Choose at least one website to search", "error");
            return;
          }
          searchMutation.mutate();
        }}
        onClearCache={() => clearCacheMutation.mutate()}
        loading={searchMutation.isPending}
        clearingCache={clearCacheMutation.isPending}
      />
      <div className="filter-stack">
        <StoreFilter
          selected={searchStores}
          onChange={setSearchStores}
          label="Websites to search"
          note="Unchecked websites are not queried and will not wait for responses."
        />
        <StoreFilter
          selected={displayStores}
          onChange={setDisplayStores}
          label="Stores to show"
          note="Only controls which returned products are visible."
        />
      </div>

      <div className="section-title">
        <h3>ผลลัพธ์ที่ใกล้เคียงที่สุด</h3>
        <span>{allCandidates.length} รายการ</span>
      </div>

      {result && (
        <div className="store-status-row">
          {displayStores.map((slug) => (
            <StoreStatusBadge
              key={slug}
              status={result.storeStatuses[slug] ?? { status: "not_searched", message: "Not searched" }}
            />
          ))}
        </div>
      )}

      {!result && <div className="empty-state">เริ่มค้นหาเพื่อดูสินค้าจากร้านค้าจริง</div>}

      {viewMode === "table" && allCandidates.length > 0 && (
        <ProductResultTable candidates={allCandidates} onWatch={setSelectedCandidate} />
      )}

      {viewMode === "card" && result && (
        <div className="store-result-grid" style={storeGridStyle}>
          {displayStores.map((slug) => (
            <div key={slug} className="store-column">
              <div className="store-column-header">
                <h4>{storeLabel(slug)}</h4>
                {result.storeSearchUrls[slug] && (
                  <button
                    className="store-query-button"
                    type="button"
                    title={result.storeSearchUrls[slug]}
                    onClick={() => openExternal(result.storeSearchUrls[slug] ?? "")}
                  >
                    <ExternalLink size={15} />
                    Query
                  </button>
                )}
              </div>
              {(result.resultsByStore[slug] ?? []).map((candidate) => (
                <ProductCard key={candidate.id} candidate={candidate} onWatch={setSelectedCandidate} />
              ))}
              {(result.resultsByStore[slug] ?? []).length === 0 && (
                <div className="store-column-message">
                  {result.storeStatuses[slug]?.status === "loading" && <span className="loading-spinner" aria-hidden="true" />}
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
