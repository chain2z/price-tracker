import { formatBaht } from "../lib/format";

export default function PriceBadge({ label, value, strong }: { label: string; value?: number | null; strong?: boolean }) {
  return (
    <div className={`price-badge ${strong ? "strong" : ""}`}>
      <span>{label}</span>
      <b>{formatBaht(value)}</b>
    </div>
  );
}
