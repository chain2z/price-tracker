declare global {
  interface Window {
    __TAURI__?: {
      shell?: {
        open?: (url: string) => Promise<void>;
      };
    };
  }
}

export async function openExternal(url: string): Promise<void> {
  if (!url.startsWith("http://") && !url.startsWith("https://")) return;
  const tauriOpen = window.__TAURI__?.shell?.open;
  if (tauriOpen) {
    await tauriOpen(url);
    return;
  }
  window.open(url, "_blank", "noopener,noreferrer");
}

export async function openManyExternal(urls: string[]): Promise<void> {
  const unique = Array.from(new Set(urls.filter(Boolean)));
  if (unique.length > 10 && !window.confirm(`กำลังจะเปิด ${unique.length} แท็บ ต้องการดำเนินการต่อหรือไม่?`)) {
    return;
  }
  for (const url of unique) {
    await openExternal(url);
  }
}
