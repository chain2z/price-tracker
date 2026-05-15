import { useEffect } from "react";
import AppShell from "./components/AppShell";
import PriceHistoryPage from "./pages/PriceHistoryPage";
import SearchPage from "./pages/SearchPage";
import SettingsPage from "./pages/SettingsPage";
import WatchlistPage from "./pages/WatchlistPage";
import { useUiStore } from "./stores/uiStore";

export default function App() {
  const { page, toast, clearToast } = useUiStore();

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(clearToast, 4200);
    return () => window.clearTimeout(timer);
  }, [toast, clearToast]);

  return (
    <AppShell>
      {page === "search" && <SearchPage />}
      {page === "watchlist" && <WatchlistPage />}
      {page === "history" && <PriceHistoryPage />}
      {page === "settings" && <SettingsPage />}
      {toast && <div className={`toast toast-${toast.tone}`}>{toast.message}</div>}
    </AppShell>
  );
}
