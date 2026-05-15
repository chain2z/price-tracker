import type { ProductCandidate } from "../lib/types";

export default function CandidateSelector({
  items,
  selectedId,
  onChange
}: {
  items: ProductCandidate[];
  selectedId?: number;
  onChange: (id: number) => void;
}) {
  return (
    <select value={selectedId ?? ""} onChange={(event) => onChange(Number(event.target.value))}>
      <option value="">เลือกสินค้า</option>
      {items.map((item) => (
        <option key={item.id} value={item.id}>
          {item.storeName} - {item.title}
        </option>
      ))}
    </select>
  );
}
