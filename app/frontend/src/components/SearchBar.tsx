import { RotateCcw, Search } from "lucide-react";

interface Props {
  query: string;
  onQueryChange: (value: string) => void;
  topK: number;
  onTopKChange: (value: number) => void;
  onSubmit: () => void;
  onClearCache?: () => void;
  loading?: boolean;
  clearingCache?: boolean;
}

export default function SearchBar({ query, onQueryChange, topK, onTopKChange, onSubmit, onClearCache, loading, clearingCache }: Props) {
  return (
    <div className="toolbar">
      <div className="field grow">
        <label>ค้นหาสินค้า</label>
        <input
          value={query}
          onChange={(event) => onQueryChange(event.target.value)}
          onKeyDown={(event) => event.key === "Enter" && onSubmit()}
          placeholder="พิมพ์ชื่อสินค้า เช่น กันแดดบิโอเร 50g"
        />
      </div>
      <div className="field top-k-field">
        <label>จำนวนที่แสดง</label>
        <select value={topK} onChange={(event) => onTopKChange(Number(event.target.value))}>
          {[1, 2, 3, 5, 8, 10].map((value) => (
            <option key={value} value={value}>{value}</option>
          ))}
        </select>
      </div>
      <button className="primary-button" onClick={onSubmit} disabled={loading}>
        <Search size={18} />
        {loading ? "กำลังค้นหา" : "ค้นหา"}
      </button>
      {onClearCache && (
        <button className="secondary-button" onClick={onClearCache} disabled={clearingCache} title="Clear search cache">
          <RotateCcw size={18} />
          {clearingCache ? "Clearing" : "Clear cache"}
        </button>
      )}
    </div>
  );
}
