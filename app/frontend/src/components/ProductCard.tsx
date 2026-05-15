import { ExternalLink } from "lucide-react";
import { availabilityLabel, deliveryLabel, formatDateTime } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate } from "../lib/types";
import PriceBadge from "./PriceBadge";
import WatchlistButton from "./WatchlistButton";

export default function ProductCard({ candidate, onWatch }: { candidate: ProductCandidate; onWatch: (candidate: ProductCandidate) => void }) {
  return (
    <article className="product-card">
      {candidate.imageUrl && <img src={candidate.imageUrl} alt="" className="product-image" />}
      <div className="product-body">
        <div className="product-meta">
          <span className={`store-dot ${candidate.storeSlug}`}>{candidate.storeName}</span>
          <span>{availabilityLabel(candidate.availability)}</span>
        </div>
        <h3>{candidate.title}</h3>
        <p className="muted">{[candidate.brand, candidate.sizeText].filter(Boolean).join(" · ") || "ไม่ระบุแบรนด์/ขนาด"}</p>
        <div className="price-grid">
          <PriceBadge label="ราคาปัจจุบัน" value={candidate.currentPrice} strong />
          <PriceBadge label="ราคาปกติ" value={candidate.originalPrice} />
          <PriceBadge label="ราคาโปรโมชัน" value={candidate.promotionPrice} />
          <PriceBadge label="ราคาสมาชิก" value={candidate.memberPrice} />
        </div>
        <div className="detail-grid">
          <span>ค่าจัดส่ง: {deliveryLabel(candidate.deliveryFee, candidate.deliveryFeeStatus)}</span>
          <span>คะแนนตรงกัน: {candidate.matchScore.toFixed(0)}%</span>
          <span>อัปเดตล่าสุด: {formatDateTime(candidate.fetchedAt)}</span>
          <span>{candidate.matchReason}</span>
        </div>
        <div className="card-actions">
          <button className="ghost-button" onClick={() => openExternal(candidate.productUrl)}>
            <ExternalLink size={16} />
            เปิดหน้าสินค้า
          </button>
          <WatchlistButton candidate={candidate} onClick={onWatch} />
        </div>
      </div>
    </article>
  );
}
