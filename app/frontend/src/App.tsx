import { useEffect } from "react";
import AppShell from "./components/AppShell";
import PriceHistoryPage from "./pages/PriceHistoryPage";
import SearchPage from "./pages/SearchPage";
import SettingsPage from "./pages/SettingsPage";
import WatchlistPage from "./pages/WatchlistPage";
import { useUiStore } from "./stores/uiStore";

export default function App() {
  const { page, toast, clearToast, theme, fontSize } = useUiStore();

  useEffect(() => {
    document.documentElement.setAttribute("data-theme", theme);
    document.documentElement.setAttribute("data-font-size", fontSize);
  }, [theme, fontSize]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(clearToast, 4200);
    return () => window.clearTimeout(timer);
  }, [toast, clearToast]);

  // Keep every page mounted and just toggle visibility — in-progress searches,
  // scroll positions, and filter selections all survive navigation. Inactive
  // pages aren't laid out (display: none), so there's no layout cost.
  return (
    <AppShell>
      <div hidden={page !== "search"}><SearchPage /></div>
      <div hidden={page !== "watchlist"}><WatchlistPage /></div>
      <div hidden={page !== "history"}><PriceHistoryPage /></div>
      <div hidden={page !== "settings"}><SettingsPage /></div>
      {toast && <div className={`toast toast-${toast.tone}`}>{toast.message}</div>}
    </AppShell>
  );
}
