import { BookmarkPlus } from "lucide-react";
import type { ProductCandidate } from "../lib/types";

export default function WatchlistButton({ candidate, onClick }: { candidate: ProductCandidate; onClick: (candidate: ProductCandidate) => void }) {
  return (
    <button className="secondary-button" onClick={() => onClick(candidate)}>
      <BookmarkPlus size={16} />
      บันทึกเข้ารายการติดตาม
    </button>
  );
}
