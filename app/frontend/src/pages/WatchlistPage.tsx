import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, BellOff, Link2, Pencil, Plus, RefreshCw, Tag, Tags, Trash2 } from "lucide-react";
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
import { availabilityLabel, discountPercent, formatBaht, formatDateTime } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import AddByUrlDialog from "../components/AddByUrlDialog";
import OpenPagesButton from "../components/OpenPagesButton";
import { useUiStore } from "../stores/uiStore";
import type { WatchlistCollection } from "../lib/types";

const collectionColors = ["#0f766e", "#00a0b0", "#d97706", "#7c3aed", "#dc2626", "#2563eb"];

export default function WatchlistPage() {
  const queryClient = useQueryClient();
  const { showToast } = useUiStore();
  const [selectedTagIds, setSelectedTagIds] = useState<number[]>([]);
  const [showUntaggedOnly, setShowUntaggedOnly] = useState(false);
  const [tagSearchQuery, setTagSearchQuery] = useState("");
  const [itemSearchQuery, setItemSearchQuery] = useState("");
  const [newCollectionName, setNewCollectionName] = useState("");
  const [newCollectionColor, setNewCollectionColor] = useState(collectionColors[0]);
  const [openTagMenuFor, setOpenTagMenuFor] = useState<number | null>(null);
  const [editingCollection, setEditingCollection] = useState<{ id: number; name: string; color: string } | null>(null);
  const [addByUrlOpen, setAddByUrlOpen] = useState(false);
  // refetchInterval keeps the card in sync with backend-side background
  // refreshes (e.g., the one-shot Watsons stale-snapshot rerun that fires
  // after a deploy). 12s is a balance between responsiveness and DB load.
  const watchlist = useQuery({ queryKey: ["watchlist"], queryFn: getWatchlist, refetchInterval: 12_000 });
  const collectionsQuery = useQuery({ queryKey: ["watchlist-collections"], queryFn: getWatchlistCollections });

  const collections = collectionsQuery.data ?? [];
  const items = watchlist.data ?? [];
  const getItemTagIds = (item: { tagIds?: number[]; collectionId?: number | null }) => item.tagIds ?? (item.collectionId ? [item.collectionId] : []);
  const collectionById = useMemo(() => new Map(collections.map((collection) => [collection.id, collection])), [collections]);
  const hasUserTag = (item: { tagIds?: number[]; collectionId?: number | null }) =>
    getItemTagIds(item).some((tagId) => collectionById.get(tagId)?.isSystem === false);
  const ungroupedCount = items.filter((item) => !hasUserTag(item)).length;
  const storeCollections = useMemo(
    () => collections.filter((collection) => collection.isSystem && collection.storeSlug),
    [collections]
  );
  const storeCollectionIds = useMemo(() => new Set(storeCollections.map((collection) => collection.id)), [storeCollections]);
  const visibleCollections = useMemo(() => {
    const userCollections = collections.filter((collection) => !storeCollectionIds.has(collection.id));
    const query = tagSearchQuery.trim().toLowerCase();
    if (!query) return userCollections;
    return userCollections.filter((collection) => collection.name.toLowerCase().includes(query));
  }, [collections, storeCollectionIds, tagSearchQuery]);

  const filteredItems = useMemo(() => {
    const tagFilteredItems = showUntaggedOnly ? items.filter((item) => !hasUserTag(item)) : selectedTagIds.length === 0 ? items : items.filter((item) => {
      const itemTagIds = getItemTagIds(item);
      return selectedTagIds.every((tagId) => itemTagIds.includes(tagId));
    });
    const query = itemSearchQuery.trim().toLowerCase();
    if (!query) return tagFilteredItems;
    return tagFilteredItems.filter((item) => {
      const tagNames = getItemTagIds(item).map((tagId) => collectionById.get(tagId)?.name ?? "").join(" ");
      return [
        item.displayName,
        item.productTitle,
        item.userQuery,
        item.storeName,
        item.storeSlug,
        item.brand,
        item.sizeText,
        tagNames
      ].filter(Boolean).join(" ").toLowerCase().includes(query);
    });
  }, [items, selectedTagIds, showUntaggedOnly, itemSearchQuery, collectionById]);

  const toggleSelectedTag = (tagId: number) => {
    setShowUntaggedOnly(false);
    setSelectedTagIds((current) => current.includes(tagId) ? current.filter((id) => id !== tagId) : [...current, tagId]);
  };

  const toggleSelectedStoreTag = (tagId: number) => {
    setShowUntaggedOnly(false);
    setSelectedTagIds((current) => {
      const withoutStores = current.filter((id) => !storeCollectionIds.has(id));
      // Single-select: clicking the active store deselects; otherwise replace
      // any other store filter while keeping user-tag selections intact.
      if (current.includes(tagId)) return withoutStores;
      return [...withoutStores, tagId];
    });
  };

  const canApplyTagToItem = (collection: WatchlistCollection, itemStoreSlug: string) => !collection.storeSlug || collection.storeSlug === itemStoreSlug;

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
      setShowUntaggedOnly(false);
      setSelectedTagIds([collection.id]);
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
      setSelectedTagIds((current) => current.filter((tagId) => tagId !== deletedId));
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
          <button className="secondary-button" type="button" onClick={() => setAddByUrlOpen(true)}>
            <Link2 size={16} />
            เพิ่มจาก URL
          </button>
          <button className="primary-button" onClick={() => refreshMutation.mutate()} disabled={refreshMutation.isPending}>
            <RefreshCw size={16} />
            รีเฟรชราคา
          </button>
        </div>
      </header>

      {addByUrlOpen && (
        <AddByUrlDialog
          onCancel={() => setAddByUrlOpen(false)}
          onSaved={() => {
            setAddByUrlOpen(false);
            invalidateWatchlist();
            showToast("เพิ่มสินค้าจาก URL แล้ว", "success");
          }}
        />
      )}

      {items.length === 0 && <div className="empty-state">ยังไม่มีรายการติดตามราคา</div>}

      {items.length > 0 && (
        <div className="watchlist-layout">
          <aside className="collection-sidebar">
            <div className="collection-sidebar-header">
              <h3>แท็ก</h3>
              <span>{items.length}</span>
            </div>

            <input
              className="watchlist-search"
              value={tagSearchQuery}
              onChange={(event) => setTagSearchQuery(event.target.value)}
              placeholder="ค้นหาแท็ก"
            />

            <button className={`collection-row ${!showUntaggedOnly && selectedTagIds.length === 0 ? "active" : ""}`} onClick={() => {
              setShowUntaggedOnly(false);
              setSelectedTagIds([]);
            }}>
              <Tags size={16} />
              <span>ทั้งหมด</span>
              <b>{items.length}</b>
            </button>
            <button className={`collection-row ${showUntaggedOnly ? "active" : ""}`} onClick={() => {
              setShowUntaggedOnly(true);
              setSelectedTagIds([]);
            }}>
              <Tag size={16} />
              <span>ไม่มีแท็ก</span>
              <b>{ungroupedCount}</b>
            </button>

            {storeCollections.length > 0 && (
              <div className="store-tag-list">
                <div className="store-tag-list-label">ร้านค้า</div>
                {storeCollections.map((collection) => (
                  <button
                    key={collection.id}
                    type="button"
                    className={`collection-row ${selectedTagIds.includes(collection.id) ? "active" : ""}`}
                    onClick={() => toggleSelectedStoreTag(collection.id)}
                  >
                    <i style={{ background: collection.color }} />
                    <span>{collection.name}</span>
                    <b>{collection.itemCount}</b>
                  </button>
                ))}
              </div>
            )}

            <div className="collection-list">
              {visibleCollections.map((collection) => (
                <div key={collection.id} className={`collection-row-wrapper ${collection.isSystem ? "system" : ""} ${selectedTagIds.includes(collection.id) ? "active" : ""}`}>
                  <button className="collection-row" onClick={() => toggleSelectedTag(collection.id)}>
                    <i style={{ background: collection.color }} />
                    <span>{collection.name}</span>
                    <b>{collection.itemCount}</b>
                  </button>
                  <button
                    className="mini-icon-button"
                    disabled={collection.isSystem}
                    title="แก้ไขแท็ก"
                    onClick={() => setEditingCollection({ id: collection.id, name: collection.name, color: collection.color })}
                  >
                    <Pencil size={14} />
                  </button>
                  <button
                    className="mini-icon-button"
                    disabled={collection.isSystem}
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
              {visibleCollections.length === 0 && <span className="tag-menu-empty">ไม่พบแท็ก</span>}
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

          <div className="watchlist-results">
            <input
              className="watchlist-search"
              value={itemSearchQuery}
              onChange={(event) => setItemSearchQuery(event.target.value)}
              placeholder="ค้นหารายการติดตาม"
            />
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
                    <b>
                      {formatBaht(item.latestPrice)}
                      {item.latestOriginalPrice != null && item.latestPrice != null && item.latestOriginalPrice > item.latestPrice && (
                        <span className="price-was">{formatBaht(item.latestOriginalPrice)}</span>
                      )}
                      {(() => {
                        const discount = discountPercent(item.latestPrice, item.latestOriginalPrice);
                        return discount != null ? <span className="discount-tag">-{discount}%</span> : null;
                      })()}
                    </b>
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
                        disabled={collection.isSystem}
                        style={{ "--tag-color": collection.color } as CSSProperties}
                        title="นำแท็กออก"
                        onClick={() => {
                          if (!collection.isSystem) updateMutation.mutate({ id: item.id, tagIds: tagIds.filter((tagId) => tagId !== collection.id) });
                        }}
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
                          {collections.filter((collection) => canApplyTagToItem(collection, item.storeSlug)).map((collection) => {
                            const isActive = tagIds.includes(collection.id);
                            return (
                              <button
                                key={collection.id}
                                type="button"
                                className={isActive ? "active" : ""}
                                disabled={collection.isSystem && isActive}
                                onClick={() => {
                                  if (collection.isSystem && isActive) return;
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
              {filteredItems.length === 0 && <div className="empty-state">ไม่พบรายการติดตาม</div>}
            </div>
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
