import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import CandidateSelector from "../components/CandidateSelector";
import PriceHistoryChart from "../components/PriceHistoryChart";
import { getPriceHistory, getWatchlist } from "../lib/api";
import { formatBaht, formatDateTime } from "../lib/format";
import type { ProductCandidate } from "../lib/types";

export default function PriceHistoryPage() {
  const [selectedId, setSelectedId] = useState<number | undefined>();
  const watchlist = useQuery({ queryKey: ["watchlist"], queryFn: getWatchlist });
  const history = useQuery({
    queryKey: ["price-history", selectedId],
    queryFn: () => getPriceHistory(selectedId ?? 0),
    enabled: Boolean(selectedId)
  });

  const selectorItems: ProductCandidate[] = useMemo(
    () =>
      (watchlist.data ?? []).map((item) => ({
        id: item.id,
        storeSlug: item.storeSlug,
        storeName: item.storeName,
        title: item.productTitle,
        productUrl: item.productUrl,
        currentPrice: item.latestPrice ?? 0,
        deliveryFeeStatus: "unknown",
        availability: "unknown",
        matchScore: 0,
        matchReason: "",
        fetchedAt: item.latestFetchedAt ?? item.createdAt
      })),
    [watchlist.data]
  );

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>ประวัติราคา</h2>
          <p>ดูกราฟราคาและตาราง snapshots ของสินค้าที่ติดตาม</p>
        </div>
      </header>

      <div className="toolbar">
        <div className="field">
          <label>เลือกสินค้า</label>
          <CandidateSelector items={selectorItems} selectedId={selectedId} onChange={setSelectedId} />
        </div>
        <div className="field category-field">
          <label>ช่วงเวลา</label>
          <select defaultValue="all">
            <option value="all">ทั้งหมด</option>
          </select>
        </div>
      </div>

      <div className="section-title">
        <h3>กราฟราคา</h3>
      </div>
      {selectedId ? <PriceHistoryChart data={history.data ?? []} /> : <div className="empty-state">เลือกสินค้าเพื่อดูประวัติราคา</div>}

      {(history.data ?? []).length > 0 && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>เวลา</th>
                <th>ราคา</th>
                <th>ราคาปกติ</th>
                <th>ราคาโปรโมชัน</th>
                <th>ราคาสมาชิก</th>
                <th>สถานะ</th>
              </tr>
            </thead>
            <tbody>
              {(history.data ?? []).map((row) => (
                <tr key={row.id}>
                  <td>{formatDateTime(row.fetchedAt)}</td>
                  <td>{formatBaht(row.price)}</td>
                  <td>{formatBaht(row.originalPrice)}</td>
                  <td>{formatBaht(row.promotionPrice)}</td>
                  <td>{formatBaht(row.memberPrice)}</td>
                  <td>{row.availability}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
