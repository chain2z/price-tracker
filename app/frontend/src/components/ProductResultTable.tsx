import { BookmarkPlus, ExternalLink } from "lucide-react";
import { availabilityLabel, deliveryLabel, formatBaht } from "../lib/format";
import { openExternal } from "../lib/openExternal";
import type { ProductCandidate } from "../lib/types";

export default function ProductResultTable({
  candidates,
  onWatch
}: {
  candidates: ProductCandidate[];
  onWatch: (candidate: ProductCandidate) => void;
}) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>ร้านค้า</th>
            <th>สินค้า</th>
            <th>ราคาปัจจุบัน</th>
            <th>โปร/สมาชิก</th>
            <th>ค่าจัดส่ง</th>
            <th>สถานะ</th>
            <th>คะแนน</th>
            <th>จัดการ</th>
          </tr>
        </thead>
        <tbody>
          {candidates.map((candidate) => (
            <tr key={`${candidate.storeSlug}-${candidate.id}`}>
              <td>{candidate.storeName}</td>
              <td>{candidate.title}</td>
              <td>{formatBaht(candidate.currentPrice)}</td>
              <td>{formatBaht(candidate.promotionPrice ?? candidate.memberPrice)}</td>
              <td>{deliveryLabel(candidate.deliveryFee, candidate.deliveryFeeStatus)}</td>
              <td>{availabilityLabel(candidate.availability)}</td>
              <td>{candidate.matchScore.toFixed(0)}%</td>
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
        </tbody>
      </table>
    </div>
  );
}
