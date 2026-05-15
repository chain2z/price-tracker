import { BarChart3, ListChecks, Search, Settings } from "lucide-react";
import { ReactNode } from "react";
import { useUiStore } from "../stores/uiStore";

const nav = [
  { id: "search", label: "ค้นหาสินค้า", icon: Search },
  { id: "watchlist", label: "รายการติดตามราคา", icon: ListChecks },
  { id: "history", label: "ประวัติราคา", icon: BarChart3 },
  { id: "settings", label: "ตั้งค่า", icon: Settings }
] as const;

export default function AppShell({ children }: { children: ReactNode }) {
  const { page, setPage } = useUiStore();

  return (
    <div className="min-h-screen bg-app text-ink">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">฿</div>
          <div>
            <h1>Price Tracker</h1>
            <p>ติดตามราคาสินค้าไทย</p>
          </div>
        </div>
        <nav className="nav-list">
          {nav.map((item) => {
            const Icon = item.icon;
            return (
              <button
                key={item.id}
                className={`nav-button ${page === item.id ? "active" : ""}`}
                onClick={() => setPage(item.id)}
                title={item.label}
              >
                <Icon size={18} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>
      </aside>
      <main className="main-area">{children}</main>
    </div>
  );
}
