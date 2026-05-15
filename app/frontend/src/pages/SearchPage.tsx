import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { addToWatchlist, searchProducts } from "../lib/api";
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
  const [category, setCategory] = useState("skincare");
  const [stores, setStores] = useState<StoreSlug[]>(["lotus", "watsons", "bigc"]);
  const [result, setResult] = useState<SearchResponse | null>(null);
  const [selectedCandidate, setSelectedCandidate] = useState<ProductCandidate | null>(null);
  const { viewMode, setViewMode, showToast } = useUiStore();

  const searchMutation = useMutation({
    mutationFn: () => searchProducts({ query, category, stores }),
    onSuccess: setResult,
    onError: () => showToast("ค้นหาไม่สำเร็จ กรุณาตรวจสอบว่า backend เปิดอยู่", "error")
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

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>ค้นหาสินค้า</h2>
          <p>เปรียบเทียบสินค้าที่ใกล้เคียงจาก Lotus's, Watsons และ Big C</p>
        </div>
        <div className="segmented">
          <button className={viewMode === "card" ? "active" : ""} onClick={() => setViewMode("card")}>มุมมองการ์ด</button>
          <button className={viewMode === "table" ? "active" : ""} onClick={() => setViewMode("table")}>มุมมองตาราง</button>
        </div>
      </header>

      <SearchBar
        query={query}
        category={category}
        onQueryChange={setQuery}
        onCategoryChange={setCategory}
        onSubmit={() => searchMutation.mutate()}
        loading={searchMutation.isPending}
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

      {!result && <div className="empty-state">เริ่มค้นหาเพื่อดูสินค้าจาก mock adapters</div>}

      {viewMode === "table" && allCandidates.length > 0 && (
        <ProductResultTable candidates={allCandidates} onWatch={setSelectedCandidate} />
      )}

      {viewMode === "card" && result && (
        <div className="store-result-grid">
          {stores.map((slug) => (
            <div key={slug} className="store-column">
              <h4>{slug === "lotus" ? "Lotus's" : slug === "watsons" ? "Watsons" : "Big C"}</h4>
              {(result.resultsByStore[slug] ?? []).map((candidate) => (
                <ProductCard key={candidate.id} candidate={candidate} onWatch={setSelectedCandidate} />
              ))}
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
