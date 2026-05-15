import { useState } from "react";
import type { ProductCandidate } from "../lib/types";

export default function TargetPriceDialog({
  candidate,
  onCancel,
  onSave
}: {
  candidate: ProductCandidate;
  onCancel: () => void;
  onSave: (targetPrice: number | null) => void;
}) {
  const [targetPrice, setTargetPrice] = useState("");

  return (
    <div className="dialog-backdrop">
      <div className="dialog">
        <h3>บันทึกเข้ารายการติดตาม</h3>
        <p>{candidate.title}</p>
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
        <div className="dialog-actions">
          <button className="ghost-button" onClick={onCancel}>ยกเลิก</button>
          <button className="primary-button" onClick={() => onSave(targetPrice ? Number(targetPrice) : null)}>บันทึก</button>
        </div>
      </div>
    </div>
  );
}
