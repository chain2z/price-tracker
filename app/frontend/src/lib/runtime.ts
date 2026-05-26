import { invoke } from "@tauri-apps/api/core";

declare global {
  interface Window {
    __TAURI__?: unknown;
    __TAURI_INTERNALS__?: unknown;
  }
}

export function isTauriRuntime(): boolean {
  return typeof window.__TAURI_INTERNALS__ !== "undefined" || typeof window.__TAURI__ !== "undefined";
}

// Dev override. When running `vite dev` the frontend is on :1420 and the API
// on :8000 — point .env.development at it. In the Tauri build this is empty
// and we ask the Rust side for the sidecar port instead.
const DEV_FALLBACK = import.meta.env.VITE_API_BASE_URL as string | undefined;

let resolvedApiBase: string | null = null;
let resolveInFlight: Promise<string> | null = null;

async function fetchTauriBackendUrl(retries = 30, delayMs = 200): Promise<string> {
  // The Tauri shell spawns the backend during setup, but the webview can finish
  // loading before the backend has reported its port. Retry briefly so the very
  // first request after cold-start succeeds.
  let lastError: unknown = null;
  for (let i = 0; i < retries; i++) {
    try {
      const url = await invoke<string>("backend_url");
      if (typeof url === "string" && url) return url;
    } catch (error) {
      lastError = error;
    }
    await new Promise((resolve) => setTimeout(resolve, delayMs));
  }
  throw new Error(`backend_url unavailable: ${lastError ?? "unknown"}`);
}

async function resolveApiBase(): Promise<string> {
  if (DEV_FALLBACK) return DEV_FALLBACK;
  if (isTauriRuntime()) {
    return await fetchTauriBackendUrl();
  }
  // PyInstaller/uvicorn browser mode: the SPA and the API share an origin.
  if (typeof window !== "undefined" && window.location && window.location.origin) {
    return window.location.origin;
  }
  return "http://127.0.0.1:8000";
}

export function getApiBase(): Promise<string> {
  if (resolvedApiBase) return Promise.resolve(resolvedApiBase);
  if (!resolveInFlight) {
    resolveInFlight = resolveApiBase()
      .then((base) => {
        resolvedApiBase = base;
        return base;
      })
      .catch((error) => {
        // Don't cache a failure — let the next caller try again.
        resolveInFlight = null;
        throw error;
      });
  }
  return resolveInFlight;
}

export function apiBaseSync(): string | null {
  return resolvedApiBase;
}

export function imageProxyUrl(url: string | null | undefined, storeSlug?: string | null): string {
  if (!url) return "";
  if (storeSlug !== "tops") return url;
  const base = apiBaseSync();
  if (!base) return url;
  return `${base}/api/image-proxy?url=${encodeURIComponent(url)}`;
}
