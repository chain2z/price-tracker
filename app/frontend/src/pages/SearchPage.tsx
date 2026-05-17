import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { useMemo, useState, type CSSProperties } from "react";
import { addToWatchlist, clearSearchCache, searchProducts } from "../lib/api";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate, SearchResponse, StoreSlug } from "../lib/types";
import ProductCard from "../components/ProductCard";
import ProductResultTable from "../components/ProductResultTable";
import SearchBar from "../components/SearchBar";
import StoreFilter from "../components/StoreFilter";
import StoreStatusBadge from "../components/StoreStatusBadge";
import TargetPriceDialog from "../components/TargetPriceDialog";
import { useUiStore } from "../stores/uiStore";

export default function SearchPage() {
  const queryClient = useQueryClient();
  const [query, setQuery] = useState("กันแดดบิโอเร 50g");
  const [stores, setStores] = useState<StoreSlug[]>(["lotus", "watsons", "bigc", "tops", "konvy"]);
  const [topK, setTopK] = useState(3);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<ProductCandidate | null>(null);
  const { viewMode, setViewMode, showToast } = useUiStore();

  const searchMutation = useMutation({
    mutationFn: () => searchProducts({ query, stores, topK }),
    onSuccess: setResult,
    onError: () => showToast("ค้นหาไม่สำเร็จ กรุณาตรวจสอบว่า backend เปิดอยู่", "error")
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
    return Object.values(result.resultsByStore).flat();
  }, [result]);
  const storeGridStyle = { "--store-columns": Math.max(stores.length, 1) } as CSSProperties;
  const storeLabel = (slug: StoreSlug) => slug === "lotus" ? "Lotus's" : slug === "watsons" ? "Watsons" : slug === "bigc" ? "Big C" : slug === "tops" ? "Tops" : "Konvy";
  const storeEmptyMessage = (slug: StoreSlug) => {
    const status = result?.storeStatuses[slug];
    if (status?.status === "no_products_found") return status.message ?? "ไม่พบสินค้าที่ตรงกับคำค้นหาในร้านนี้";
    if (status?.status === "adapter_blocked") return status.message ?? "ร้านค้าปฏิเสธหรือบล็อกการค้นหา";
    if (status?.status === "loading") return status.message ?? "กำลังโหลดข้อมูลสินค้า กรุณาลองค้นหาอีกครั้ง";
    if (status?.status === "timeout") return status.message ?? "ร้านค้านี้ตอบช้าเกินเวลาที่กำหนด";
    if (status?.status && status.status !== "success") return status.message ?? "ยังไม่มีข้อมูลจากร้านค้านี้";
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
        onSubmit={() => searchMutation.mutate()}
        onClearCache={() => clearCacheMutation.mutate()}
        loading={searchMutation.isPending}
        clearingCache={clearCacheMutation.isPending}
      />
      <StoreFilter selected={stores} onChange={setStores} />

      <div className="section-title">
        <h3>ผลลัพธ์ที่ใกล้เคียงที่สุด</h3>
        <span>{allCandidates.length} รายการ</span>
      </div>

      {result && (
        <div className="store-status-row">
          {stores.map((slug) => (
            <StoreStatusBadge key={slug} status={result.storeStatuses[slug]} />
          ))}
        </div>
      )}

      {!result && <div className="empty-state">เริ่มค้นหาเพื่อดูสินค้าจากร้านค้าจริง</div>}

      {viewMode === "table" && allCandidates.length > 0 && (
        <ProductResultTable candidates={allCandidates} onWatch={setSelectedCandidate} />
      )}

      {viewMode === "card" && result && (
        <div className="store-result-grid" style={storeGridStyle}>
          {stores.map((slug) => (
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
                <div className="store-column-message">{storeEmptyMessage(slug)}</div>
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
