import type { StoreSlug } from "../lib/types";

export const storeOptions: Array<{ slug: StoreSlug; label: string }> = [
  { slug: "lotus", label: "Lotus's" },
  { slug: "watsons", label: "Watsons" },
  { slug: "bigc", label: "Big C" },
  { slug: "tops", label: "Tops" },
  { slug: "konvy", label: "Konvy" }
];

interface StoreFilterProps {
  selected: StoreSlug[];
  onChange: (stores: StoreSlug[]) => void;
  label: string;
  note?: string;
}

export default function StoreFilter({ selected, onChange, label, note }: StoreFilterProps) {
  return (
    <div className="store-filter">
      <div className="store-filter-copy">
        <span>{label}</span>
        {note && <small>{note}</small>}
      </div>
      {storeOptions.map((store) => (
        <label key={store.slug} className="check-pill">
          <input
            type="checkbox"
            checked={selected.includes(store.slug)}
            onChange={(event) => {
              if (event.target.checked) onChange([...selected, store.slug]);
              else onChange(selected.filter((item) => item !== store.slug));
            }}
          />
          {store.label}
        </label>
      ))}
    </div>
  );
}
