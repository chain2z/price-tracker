import { BookmarkPlus, ChevronDown, ChevronsUpDown, ChevronUp, ExternalLink } from "lucide-react";
import { useMemo, useState } from "react";
import { availabilityLabel, deliveryLabel, discountPercent, formatBaht } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate } from "../lib/types";
import ProductRowSkeleton from "./ProductRowSkeleton";

type SortKey =
  | "storeName"
  | "title"
  | "currentPrice"
  | "promoOrMember"
  | "deliveryFee"
  | "availability"
  | "matchScore";

type SortDirection = "asc" | "desc";

const columns: { key: SortKey | null; label: string; align?: "right" }[] = [
  { key: "storeName", label: "ร้านค้า" },
  { key: "title", label: "สินค้า" },
  { key: "currentPrice", label: "ราคาปัจจุบัน", align: "right" },
  { key: "promoOrMember", label: "โปร/สมาชิก", align: "right" },
  { key: "deliveryFee", label: "ค่าจัดส่ง", align: "right" },
  { key: "availability", label: "สถานะ" },
  { key: "matchScore", label: "คะแนน", align: "right" },
  { key: null, label: "จัดการ" }
];

function promoMemberPrice(candidate: ProductCandidate) {
  return candidate.promotionPrice ?? candidate.memberPrice ?? null;
}

function sortValue(candidate: ProductCandidate, key: SortKey): number | string | null {
  switch (key) {
    case "storeName": return candidate.storeName;
    case "title": return candidate.title;
    case "currentPrice": return candidate.currentPrice > 0 ? candidate.currentPrice : null;
    case "promoOrMember": return promoMemberPrice(candidate);
    case "deliveryFee": return candidate.deliveryFee ?? null;
    case "availability": return availabilityLabel(candidate.availability);
    case "matchScore": return candidate.matchScore;
  }
}

function compareValues(a: number | string | null, b: number | string | null, direction: SortDirection) {
  const aMissing = a === null || a === undefined || (typeof a === "number" && Number.isNaN(a));
  const bMissing = b === null || b === undefined || (typeof b === "number" && Number.isNaN(b));
  if (aMissing && bMissing) return 0;
  if (aMissing) return 1;
  if (bMissing) return -1;
  const factor = direction === "asc" ? 1 : -1;
  if (typeof a === "number" && typeof b === "number") return (a - b) * factor;
  return String(a).localeCompare(String(b), undefined, { sensitivity: "base", numeric: true }) * factor;
}

export default function ProductResultTable({
  candidates,
  onWatch,
  skeletonRows = 0
}: {
  candidates: ProductCandidate[];
  onWatch: (candidate: ProductCandidate) => void;
  skeletonRows?: number;
}) {
  const [sortKey, setSortKey] = useState<SortKey | null>(null);
  const [sortDirection, setSortDirection] = useState<SortDirection>("asc");

  const toggleSort = (key: SortKey) => {
    if (sortKey !== key) {
      setSortKey(key);
      setSortDirection("asc");
      return;
    }
    if (sortDirection === "asc") {
      setSortDirection("desc");
      return;
    }
    setSortKey(null);
    setSortDirection("asc");
  };

  const sortedCandidates = useMemo(() => {
    if (!sortKey) return candidates;
    return [...candidates].sort((left, right) =>
      compareValues(sortValue(left, sortKey), sortValue(right, sortKey), sortDirection)
        || right.matchScore - left.matchScore
    );
  }, [candidates, sortKey, sortDirection]);

  const sortIcon = (key: SortKey) => {
    if (sortKey !== key) return <ChevronsUpDown size={13} className="sort-icon sort-icon-idle" />;
    return sortDirection === "asc"
      ? <ChevronUp size={13} className="sort-icon" />
      : <ChevronDown size={13} className="sort-icon" />;
  };

  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((column) => {
              if (!column.key) {
                return (
                  <th key={column.label} className={column.align === "right" ? "th-right" : undefined}>
                    {column.label}
                  </th>
                );
              }
              const isActive = sortKey === column.key;
              return (
                <th
                  key={column.label}
                  className={`th-sortable${column.align === "right" ? " th-right" : ""}${isActive ? " th-sort-active" : ""}`}
                >
                  <button type="button" className="th-sort-button" onClick={() => toggleSort(column.key as SortKey)}>
                    <span>{column.label}</span>
                    {sortIcon(column.key)}
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {sortedCandidates.map((candidate) => (
            <tr key={`${candidate.storeSlug}-${candidate.id}`}>
              <td>{candidate.storeName}</td>
              <td>{candidate.title}</td>
              <td className="td-right">
                {formatBaht(candidate.currentPrice)}
                {candidate.originalPrice != null && candidate.originalPrice > candidate.currentPrice && (
                  <span className="price-was">{formatBaht(candidate.originalPrice)}</span>
                )}
                {(() => {
                  const discount = discountPercent(candidate.currentPrice, candidate.originalPrice);
                  return discount != null ? <span className="discount-tag">-{discount}%</span> : null;
                })()}
              </td>
              <td className="td-right">{formatBaht(promoMemberPrice(candidate))}</td>
              <td className="td-right">{deliveryLabel(candidate.deliveryFee, candidate.deliveryFeeStatus)}</td>
              <td>{availabilityLabel(candidate.availability)}</td>
              <td className="td-right">{candidate.matchScore.toFixed(0)}%</td>
              <td>
                <div className="row-actions">
                  <button title="เปิดหน้าสินค้า" onClick={() => openExternal(candidate.productUrl)}>
                    <ExternalLink size={15} />
                  </button>
                  <button title="บันทึกเข้ารายการติดตาม" onClick={() => onWatch(candidate)}>
                    <BookmarkPlus size={15} />
                  </button>
                </div>
              </td>
            </tr>
          ))}
          {Array.from({ length: skeletonRows }).map((_, index) => (
            <ProductRowSkeleton key={`skeleton-${index}`} />
          ))}
        </tbody>
      </table>
    </div>
  );
}
