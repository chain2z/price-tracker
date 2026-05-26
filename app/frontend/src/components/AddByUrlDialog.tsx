import { useMutation } from "@tanstack/react-query";
import { Link2, Loader2 } from "lucide-react";
import { useState } from "react";
import { addWatchlistByUrl, previewWatchlistUrl } from "../lib/api";
import { formatBaht } from "../lib/format";
import { imageProxyUrl } from "../lib/runtime";
import type { ProductCandidate, WatchlistItem } from "../lib/types";

export default function AddByUrlDialog({
  onCancel,
  onSaved
}: {
  onCancel: () => void;
  onSaved: (item: WatchlistItem) => void;
}) {
  const [url, setUrl] = useState("");
  const [targetPrice, setTargetPrice] = useState("");
  const [notify, setNotify] = useState(true);
  const [preview, setPreview] = useState<ProductCandidate | null>(null);
  const [error, setError] = useState<string | null>(null);

  const previewMutation = useMutation({
    mutationFn: previewWatchlistUrl,
    onSuccess: (candidate) => {
      setPreview(candidate);
      setError(null);
    },
    onError: (err) => {
      setPreview(null);
      setError(err instanceof Error ? err.message : "ดึงข้อมูลไม่สำเร็จ");
    }
  });

  const saveMutation = useMutation({
    mutationFn: addWatchlistByUrl,
    onSuccess: (item) => onSaved(item),
    onError: (err) => setError(err instanceof Error ? err.message : "บันทึกไม่สำเร็จ")
  });

  const trimmedUrl = url.trim();

  return (
    <div className="dialog-backdrop">
      <div className="dialog add-by-url-dialog">
        <h3>เพิ่มสินค้าจาก URL</h3>
        <p>วาง URL จาก Lotus's, Watsons, Big C, Tops หรือ Konvy</p>

        <label className="field">
          <span>URL สินค้า</span>
          <input
            type="url"
            value={url}
            onChange={(event) => {
              setUrl(event.target.value);
              setPreview(null);
              setError(null);
            }}
            placeholder="https://www.lotuss.com/th/product/..."
            autoFocus
          />
        </label>

        <div className="dialog-actions" style={{ justifyContent: "flex-start" }}>
          <button
            className="secondary-button"
            type="button"
            disabled={!trimmedUrl || previewMutation.isPending}
            onClick={() => previewMutation.mutate(trimmedUrl)}
          >
            {previewMutation.isPending ? <Loader2 size={15} className="spin" /> : <Link2 size={15} />}
            ดึงข้อมูลสินค้า
          </button>
        </div>

        {error && <div className="dialog-error">{error}</div>}

        {preview && (
          <div className="add-by-url-preview">
            {preview.imageUrl && <img src={imageProxyUrl(preview.imageUrl, preview.storeSlug)} alt={preview.title} referrerPolicy="no-referrer" />}
            <div className="add-by-url-preview-body">
              <div className="add-by-url-store">{preview.storeName}</div>
              <div className="add-by-url-title">{preview.title}</div>
              <div className="add-by-url-price">
                <strong>{formatBaht(preview.currentPrice)}</strong>
                {preview.originalPrice && preview.originalPrice > preview.currentPrice && (
                  <span className="add-by-url-original">{formatBaht(preview.originalPrice)}</span>
                )}
              </div>
            </div>
          </div>
        )}

        {preview && (
          <>
            <label className="field">
              <span>ราคาเป้าหมาย</span>
              <input
                type="number"
                min="0"
                value={targetPrice}
                onChange={(event) => setTargetPrice(event.target.value)}
                placeholder="ไม่บังคับ"
              />
            </label>
            <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: 8 }}>
              <input
                type="checkbox"
                checked={notify}
                onChange={(event) => setNotify(event.target.checked)}
              />
              <span>แจ้งเตือนเมื่อราคาต่ำกว่าเป้าหมาย</span>
            </label>
          </>
        )}

        <div className="dialog-actions">
          <button className="ghost-button" type="button" onClick={onCancel}>ยกเลิก</button>
          <button
            className="primary-button"
            type="button"
            disabled={!preview || saveMutation.isPending}
            onClick={() =>
              saveMutation.mutate({
                url: trimmedUrl,
                targetPrice: targetPrice ? Number(targetPrice) : null,
                notifyWhenBelowTarget: notify
              })
            }
          >
            {saveMutation.isPending ? <Loader2 size={15} className="spin" /> : null}
            บันทึก
          </button>
        </div>
      </div>
    </div>
  );
}
