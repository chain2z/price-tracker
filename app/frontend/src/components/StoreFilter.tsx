import type { StoreSlug } from "../lib/types";

const stores: Array<{ slug: StoreSlug; label: string }> = [
  { slug: "lotus", label: "Lotus's" },
  { slug: "watsons", label: "Watsons" },
  { slug: "bigc", label: "Big C" },
  { slug: "tops", label: "Tops" },
  { slug: "konvy", label: "Konvy" }
];

export default function StoreFilter({ selected, onChange }: { selected: StoreSlug[]; onChange: (stores: StoreSlug[]) => void }) {
  return (
    <div className="store-filter">
      <span>ร้านค้า</span>
      {stores.map((store) => (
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
