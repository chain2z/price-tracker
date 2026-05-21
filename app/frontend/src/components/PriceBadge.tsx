import { discountPercent, formatBaht } from "../lib/format";

export default function PriceBadge({ label, value, original, strong }: { label: string; value?: number | null; original?: number | null; strong?: boolean }) {
  const showOriginal = original != null && value != null && original > value;
  const discount = discountPercent(value, original);
  return (
    <div className={`price-badge ${strong ? "strong" : ""}`}>
      <span>{label}</span>
      <b>
        {formatBaht(value)}
        {showOriginal && <span className="price-was">{formatBaht(original)}</span>}
        {discount != null && <span className="discount-tag">-{discount}%</span>}
      </b>
    </div>
  );
}
