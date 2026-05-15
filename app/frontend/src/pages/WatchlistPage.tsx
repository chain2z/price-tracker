import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, RefreshCw, Trash2 } from "lucide-react";
import { deleteWatchlistItem, getWatchlist, refreshWatchlist, updateWatchlistItem } from "../lib/api";
import { availabilityLabel, formatBaht, formatDateTime } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import OpenPagesButton from "../components/OpenPagesButton";
import { useUiStore } from "../stores/uiStore";

export default function WatchlistPage() {
  const queryClient = useQueryClient();
  const { showToast } = useUiStore();
  const watchlist = useQuery({ queryKey: ["watchlist"], queryFn: getWatchlist });

  const refreshMutation = useMutation({
    mutationFn: refreshWatchlist,
    onSuccess: (response) => {
      queryClient.invalidateQueries({ queryKey: ["watchlist"] });
      response.notifications.forEach((note) => showToast(note.message, "success"));
      if (response.notifications.length === 0) showToast("รีเฟรชราคาแล้ว", "success");
    }
  });

  const deleteMutation = useMutation({
    mutationFn: deleteWatchlistItem,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["watchlist"] });
      showToast("ลบรายการติดตามแล้ว", "success");
    }
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, targetPrice, notifyWhenBelowTarget, isActive }: { id: number; targetPrice?: number | null; notifyWhenBelowTarget?: boolean; isActive?: boolean }) =>
      updateWatchlistItem(id, { targetPrice, notifyWhenBelowTarget, isActive }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["watchlist"] })
  });

  const items = watchlist.data ?? [];

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>รายการติดตามราคา</h2>
          <p>จัดการราคาเป้าหมายและรีเฟรชราคาจาก mock adapters</p>
        </div>
        <div className="header-actions">
          <OpenPagesButton urls={items.map((item) => item.productUrl)} />
          <button className="primary-button" onClick={() => refreshMutation.mutate()} disabled={refreshMutation.isPending}>
            <RefreshCw size={16} />
            รีเฟรชราคา
          </button>
        </div>
      </header>

      {items.length === 0 && <div className="empty-state">ยังไม่มีรายการติดตามราคา</div>}

      <div className="watch-grid">
        {items.map((item) => (
          <article key={item.id} className="watch-card">
            <div>
              <span className={`store-dot ${item.storeSlug}`}>{item.storeName}</span>
              <h3>{item.productTitle}</h3>
              <p className="muted">{[item.brand, item.sizeText].filter(Boolean).join(" · ")}</p>
            </div>
            <div className="watch-prices">
              <div>
                <span>ราคาล่าสุด</span>
                <b>{formatBaht(item.latestPrice)}</b>
              </div>
              <div>
                <span>ราคาเป้าหมาย</span>
                <input
                  type="number"
                  value={item.targetPrice ?? ""}
                  placeholder="ไม่ตั้ง"
                  onChange={(event) => updateMutation.mutate({ id: item.id, targetPrice: event.target.value ? Number(event.target.value) : null })}
                />
              </div>
            </div>
            <div className="detail-grid">
              <span>{item.belowTarget ? "ต่ำกว่าราคาเป้าหมาย" : "ยังไม่ถึงราคาเป้าหมาย"}</span>
              <span>{availabilityLabel(item.latestAvailability ?? "unknown")}</span>
              <span>อัปเดตล่าสุด: {formatDateTime(item.latestFetchedAt)}</span>
            </div>
            <div className="card-actions">
              <button className="ghost-button" onClick={() => openExternal(item.productUrl)}>เปิดหน้าสินค้า</button>
              <button
                className="icon-button"
                title={item.notifyWhenBelowTarget ? "ปิดแจ้งเตือน" : "เปิดแจ้งเตือน"}
                onClick={() => updateMutation.mutate({ id: item.id, notifyWhenBelowTarget: !item.notifyWhenBelowTarget })}
              >
                {item.notifyWhenBelowTarget ? <Bell size={16} /> : <BellOff size={16} />}
              </button>
              <button className="icon-button" title="ลบ" onClick={() => deleteMutation.mutate(item.id)}>
                <Trash2 size={16} />
              </button>
            </div>
          </article>
        ))}
      </div>
    </section>
  );
}
