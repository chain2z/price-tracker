import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { ViewMode } from "../lib/types";

interface ToastState {
  message: string;
  tone: "success" | "error" | "info";
}

export type Page = "search" | "watchlist" | "history" | "settings";
export type Theme = "light" | "dark";
export type FontSize = "small" | "normal" | "large";

interface UiState {
  page: Page;
  viewMode: ViewMode;
  theme: Theme;
  fontSize: FontSize;
  defaultTopK: number;
  toast?: ToastState;
  setPage: (page: Page) => void;
  setViewMode: (mode: ViewMode) => void;
  setTheme: (theme: Theme) => void;
  setFontSize: (size: FontSize) => void;
  setDefaultTopK: (value: number) => void;
  showToast: (message: string, tone?: ToastState["tone"]) => void;
  clearToast: () => void;
  resetPreferences: () => void;
}

const PREFERENCE_DEFAULTS = {
  viewMode: "card" as ViewMode,
  theme: "light" as Theme,
  fontSize: "normal" as FontSize,
  defaultTopK: 3,
};

export const useUiStore = create<UiState>()(
  persist(
    (set) => ({
      page: "search",
      ...PREFERENCE_DEFAULTS,
      setPage: (page) => set({ page }),
      setViewMode: (viewMode) => set({ viewMode }),
      setTheme: (theme) => set({ theme }),
      setFontSize: (fontSize) => set({ fontSize }),
      setDefaultTopK: (defaultTopK) => set({ defaultTopK }),
      showToast: (message, tone = "info") => set({ toast: { message, tone } }),
      clearToast: () => set({ toast: undefined }),
      resetPreferences: () => set({ ...PREFERENCE_DEFAULTS }),
    }),
    {
      name: "price-tracker-ui-prefs",
      // Only persist user preferences — never the transient page/toast.
      partialize: (state) => ({
        viewMode: state.viewMode,
        theme: state.theme,
        fontSize: state.fontSize,
        defaultTopK: state.defaultTopK,
      }),
    }
  )
);
