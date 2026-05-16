import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Pencil, Plus, RefreshCw, Tag, Tags, Trash2 } from "lucide-react";
import { type CSSProperties, useMemo, useState } from "react";
import {
  createWatchlistCollection,
  deleteWatchlistCollection,
  deleteWatchlistItem,
  getWatchlist,
  getWatchlistCollections,
  refreshWatchlist,
  updateWatchlistCollection,
  updateWatchlistItem
} from "../lib/api";
import { availabilityLabel, formatBaht, formatDateTime } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import OpenPagesButton from "../components/OpenPagesButton";
import { useUiStore } from "../stores/uiStore";

type CollectionFilter = "all" | "none" | number;

const collectionColors = ["#0f766e", "#00a0b0", "#d97706", "#7c3aed", "#dc2626", "#2563eb"];

export default function WatchlistPage() {
  const queryClient = useQueryClient();
  const { showToast } = useUiStore();
  const [selectedCollection, setSelectedCollection] = useState<CollectionFilter>("all");
  const [newCollectionName, setNewCollectionName] = useState("");
  const [newCollectionColor, setNewCollectionColor] = useState(collectionColors[0]);
  const [openTagMenuFor, setOpenTagMenuFor] = useState<number | null>(null);
  const [editingCollection, setEditingCollection] = useState<{ id: number; name: string; color: string } | null>(null);
  const watchlist = useQuery({ queryKey: ["watchlist"], queryFn: getWatchlist });
  const collectionsQuery = useQuery({ queryKey: ["watchlist-collections"], queryFn: getWatchlistCollections });

  const collections = collectionsQuery.data ?? [];
  const items = watchlist.data ?? [];
  const getItemTagIds = (item: { tagIds?: number[]; collectionId?: number | null }) => item.tagIds ?? (item.collectionId ? [item.collectionId] : []);
  const ungroupedCount = items.filter((item) => getItemTagIds(item).length === 0).length;

  const filteredItems = useMemo(() => {
    if (selectedCollection === "all") return items;
    if (selectedCollection === "none") return items.filter((item) => getItemTagIds(item).length === 0);
    return items.filter((item) => getItemTagIds(item).includes(selectedCollection));
  }, [items, selectedCollection]);

  const invalidateWatchlist = () => {
    queryClient.invalidateQueries({ queryKey: ["watchlist"] });
    queryClient.invalidateQueries({ queryKey: ["watchlist-collections"] });
  };

  const refreshMutation = useMutation({
    mutationFn: refreshWatchlist,
    onSuccess: (response) => {
      invalidateWatchlist();
      response.notifications.forEach((note) => showToast(note.message, "success"));
      if (response.notifications.length === 0) showToast("รีเฟรชราคาแล้ว", "success");
    }
  });

  const deleteMutation = useMutation({
    mutationFn: deleteWatchlistItem,
    onSuccess: () => {
      invalidateWatchlist();
      showToast("ลบรายการติดตามแล้ว", "success");
    }
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, targetPrice, notifyWhenBelowTarget, isActive, collectionId, tagIds }: { id: number; targetPrice?: number | null; notifyWhenBelowTarget?: boolean; isActive?: boolean; collectionId?: number | null; tagIds?: number[] }) =>
      updateWatchlistItem(id, { targetPrice, notifyWhenBelowTarget, isActive, collectionId, tagIds }),
    onSuccess: invalidateWatchlist
  });

  const createCollectionMutation = useMutation({
    mutationFn: () => createWatchlistCollection({ name: newCollectionName, color: newCollectionColor }),
    onSuccess: (collection) => {
      setNewCollectionName("");
      setSelectedCollection(collection.id);
      invalidateWatchlist();
      showToast("สร้างแท็กแล้ว", "success");
    },
    onError: () => showToast("สร้างแท็กไม่สำเร็จ", "error")
  });

  const renameCollectionMutation = useMutation({
    mutationFn: ({ id, name, color }: { id: number; name: string; color: string }) => updateWatchlistCollection(id, { name, color }),
    onSuccess: () => {
      setEditingCollection(null);
      invalidateWatchlist();
    },
    onError: () => showToast("แก้ไขแท็กไม่สำเร็จ", "error")
  });

  const deleteCollectionMutation = useMutation({
    mutationFn: deleteWatchlistCollection,
    onSuccess: (_response, deletedId) => {
      if (selectedCollection === deletedId) setSelectedCollection("all");
      invalidateWatchlist();
      showToast("ลบแท็กแล้ว สินค้าถูกย้ายไปไม่มีแท็ก", "success");
    }
  });

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>รายการติดตามราคา</h2>
          <p>จัดแท็กสินค้าที่ติดตามและรีเฟรชราคาล่าสุดจากร้านค้า</p>
        </div>
        <div className="header-actions">
          <OpenPagesButton urls={filteredItems.map((item) => item.productUrl)} />
          <button className="primary-button" onClick={() => refreshMutation.mutate()} disabled={refreshMutation.isPending}>
            <RefreshCw size={16} />
            รีเฟรชราคา
          </button>
        </div>
      </header>

      {items.length === 0 && <div className="empty-state">ยังไม่มีรายการติดตามราคา</div>}

      {items.length > 0 && (
        <div className="watchlist-layout">
          <aside className="collection-sidebar">
            <div className="collection-sidebar-header">
              <h3>แท็ก</h3>
              <span>{items.length}</span>
            </div>

            <button className={`collection-row ${selectedCollection === "all" ? "active" : ""}`} onClick={() => setSelectedCollection("all")}>
              <Tags size={16} />
              <span>ทั้งหมด</span>
              <b>{items.length}</b>
            </button>
            <button className={`collection-row ${selectedCollection === "none" ? "active" : ""}`} onClick={() => setSelectedCollection("none")}>
              <Tag size={16} />
              <span>ไม่มีแท็ก</span>
              <b>{ungroupedCount}</b>
            </button>

            <div className="collection-list">
              {collections.map((collection) => (
                <div key={collection.id} className={`collection-row-wrapper ${selectedCollection === collection.id ? "active" : ""}`}>
                  <button className="collection-row" onClick={() => setSelectedCollection(collection.id)}>
                    <i style={{ background: collection.color }} />
                    <span>{collection.name}</span>
                    <b>{collection.itemCount}</b>
                  </button>
                  <button
                    className="mini-icon-button"
                    title="แก้ไขแท็ก"
                    onClick={() => setEditingCollection({ id: collection.id, name: collection.name, color: collection.color })}
                  >
                    <Pencil size={14} />
                  </button>
                  <button
                    className="mini-icon-button"
                    title="ลบแท็ก"
                    onClick={() => {
                      if (window.confirm(`ลบแท็ก "${collection.name}"? สินค้าที่ใช้แท็กนี้จะยังอยู่ในรายการติดตาม`)) {
                        deleteCollectionMutation.mutate(collection.id);
                      }
                    }}
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              ))}
            </div>

            <div className="collection-create">
              <input
                value={newCollectionName}
                onChange={(event) => setNewCollectionName(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && newCollectionName.trim()) createCollectionMutation.mutate();
                }}
                placeholder="ชื่อแท็กใหม่"
              />
              <div className="color-swatches">
                {collectionColors.map((color) => (
                  <button
                    key={color}
                    className={newCollectionColor === color ? "active" : ""}
                    style={{ background: color }}
                    onClick={() => setNewCollectionColor(color)}
                    title={color}
                  />
                ))}
              </div>
              <button className="secondary-button" onClick={() => createCollectionMutation.mutate()} disabled={!newCollectionName.trim() || createCollectionMutation.isPending}>
                <Plus size={16} />
                เพิ่มแท็ก
              </button>
            </div>
          </aside>

          <div className="watch-grid">
            {filteredItems.map((item) => {
              const tagIds = getItemTagIds(item);
              const assignedCollections = collections.filter((collection) => tagIds.includes(collection.id));
              const isTagMenuOpen = openTagMenuFor === item.id;
              return (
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
                <div className="field">
                  <label>แท็ก</label>
                  <div className="tag-picker">
                    {assignedCollections.map((collection) => (
                      <button
                        key={collection.id}
                        type="button"
                        className="tag-chip active"
                        style={{ "--tag-color": collection.color } as CSSProperties}
                        title="นำแท็กออก"
                        onClick={() => updateMutation.mutate({ id: item.id, tagIds: tagIds.filter((tagId) => tagId !== collection.id) })}
                      >
                        <i />
                        {collection.name}
                      </button>
                    ))}
                    {assignedCollections.length === 0 && <span className="tag-empty">ไม่มีแท็ก</span>}
                    <div className="tag-menu-wrap">
                      <button
                        type="button"
                        className="tag-add-button"
                        title="เพิ่มแท็ก"
                        onClick={() => setOpenTagMenuFor(isTagMenuOpen ? null : item.id)}
                      >
                        <Plus size={15} />
                      </button>
                      {isTagMenuOpen && (
                        <div className="tag-menu">
                          {collections.map((collection) => {
                            const isActive = tagIds.includes(collection.id);
                            return (
                              <button
                                key={collection.id}
                                type="button"
                                className={isActive ? "active" : ""}
                                onClick={() => {
                                  const nextTagIds = isActive ? tagIds.filter((tagId) => tagId !== collection.id) : [...tagIds, collection.id];
                                  updateMutation.mutate({ id: item.id, tagIds: nextTagIds });
                                }}
                              >
                                <i style={{ background: collection.color }} />
                                <span>{collection.name}</span>
                                <b>{isActive ? "อยู่ในแท็ก" : ""}</b>
                              </button>
                            );
                          })}
                          {collections.length === 0 && <span className="tag-menu-empty">ยังไม่มีแท็ก</span>}
                        </div>
                      )}
                    </div>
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
              );
            })}
          </div>
        </div>
      )}
      {editingCollection && (
        <div className="dialog-backdrop">
          <div className="dialog tag-edit-dialog">
            <h3>แก้ไขแท็ก</h3>
            <div className="field">
              <label>ชื่อแท็ก</label>
              <input
                value={editingCollection.name}
                onChange={(event) => setEditingCollection({ ...editingCollection, name: event.target.value })}
                autoFocus
              />
            </div>
            <div className="field">
              <label>สีแท็ก</label>
              <input
                type="color"
                value={editingCollection.color}
                onChange={(event) => setEditingCollection({ ...editingCollection, color: event.target.value })}
              />
            </div>
            <div className="color-swatches">
              {collectionColors.map((color) => (
                <button
                  key={color}
                  className={editingCollection.color === color ? "active" : ""}
                  style={{ background: color }}
                  onClick={() => setEditingCollection({ ...editingCollection, color })}
                  title={color}
                />
              ))}
            </div>
            <div className="dialog-actions">
              <button className="ghost-button" onClick={() => setEditingCollection(null)}>ยกเลิก</button>
              <button
                className="primary-button"
                disabled={!editingCollection.name.trim() || renameCollectionMutation.isPending}
                onClick={() => renameCollectionMutation.mutate({
                  id: editingCollection.id,
                  name: editingCollection.name.trim(),
                  color: editingCollection.color
                })}
              >
                บันทึก
              </button>
            </div>
          </div>
        </div>
      )}
    </section>
  );
}
