import { create } from "zustand";
import type { ViewMode } from "../lib/types";

interface ToastState {
  message: string;
  tone: "success" | "error" | "info";
}

interface UiState {
  page: "search" | "watchlist" | "history" | "settings";
  viewMode: ViewMode;
  toast?: ToastState;
  setPage: (page: UiState["page"]) => void;
  setViewMode: (mode: ViewMode) => void;
  showToast: (message: string, tone?: ToastState["tone"]) => void;
  clearToast: () => void;
}

export const useUiStore = create<UiState>((set) => ({
  page: "search",
  viewMode: "card",
  setPage: (page) => set({ page }),
  setViewMode: (viewMode) => set({ viewMode }),
  showToast: (message, tone = "info") => set({ toast: { message, tone } }),
  clearToast: () => set({ toast: undefined })
}));
