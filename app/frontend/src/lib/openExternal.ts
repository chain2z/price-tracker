import { invoke } from "@tauri-apps/api/core";

declare global {
  interface Window {
    __TAURI__?: unknown;
    __TAURI_INTERNALS__?: unknown;
  }
}

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

function isTauriRuntime(): boolean {
  // Tauri v2 exposes __TAURI_INTERNALS__; v1 exposes __TAURI__.
  return typeof window.__TAURI_INTERNALS__ !== "undefined" || typeof window.__TAURI__ !== "undefined";
}

function isHttpUrl(url: string): boolean {
  return url.startsWith("http://") || url.startsWith("https://");
}

async function backendOpenUrls(urls: string[]): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/api/shell/open-urls`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ urls })
    });
    if (!response.ok) return false;
    const data = await response.json();
    return typeof data.opened === "number" && data.opened > 0;
  } catch {
    return false;
  }
}

export async function openExternal(url: string): Promise<void> {
  if (!isHttpUrl(url)) return;
  if (isTauriRuntime()) {
    try {
      await invoke("open_urls_in_browser_window", { urls: [url] });
      return;
    } catch (error) {
      console.error("Tauri open command failed; falling back to window.open", error);
    }
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export async function openManyExternal(urls: string[]): Promise<void> {
  const unique = Array.from(new Set(urls.filter(isHttpUrl)));
  if (unique.length === 0) return;
  if (unique.length > 10 && !window.confirm(`กำลังจะเปิด ${unique.length} แท็บ ต้องการดำเนินการต่อหรือไม่?`)) {
    return;
  }

  // Inside the Tauri desktop app we can spawn the system default browser with
  // an explicit "new window" flag — that's the real intended behavior.
  if (isTauriRuntime()) {
    try {
      await invoke("open_urls_in_browser_window", { urls: unique });
      return;
    } catch (error) {
      console.error("Tauri open command failed; falling back to backend shell", error);
    }
  }

  // Vite dev / plain browser: ask the backend to spawn the URLs via the OS.
  // Backend uses the same registry-based browser detection as the Tauri
  // command, so the user gets a real new window of the default browser
  // regardless of the page's popup-blocker policy.
  const ok = await backendOpenUrls(unique);
  if (ok) return;

  // Backend unreachable — last-ditch fallback: synthetic <a target=_blank>
  // clicks. Browsers may block all but the first.
  for (const url of unique) {
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.target = "_blank";
    anchor.rel = "noopener noreferrer";
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  }
}
