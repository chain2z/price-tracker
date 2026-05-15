import { Search } from "lucide-react";

interface Props {
  query: string;
  onQueryChange: (value: string) => void;
  onSubmit: () => void;
  loading?: boolean;
}

export default function SearchBar({ query, onQueryChange, onSubmit, loading }: Props) {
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
      <button className="primary-button" onClick={onSubmit} disabled={loading}>
        <Search size={18} />
        {loading ? "กำลังค้นหา" : "ค้นหา"}
      </button>
    </div>
  );
}
