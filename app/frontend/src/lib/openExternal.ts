import { invoke } from "@tauri-apps/api/core";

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
  const unique = Array.from(new Set(urls.filter((url) => url.startsWith("http://") || url.startsWith("https://"))));
  if (unique.length > 10 && !window.confirm(`กำลังจะเปิด ${unique.length} แท็บ ต้องการดำเนินการต่อหรือไม่?`)) {
    return;
  }
  if (unique.length > 0) {
    try {
      await invoke("open_urls_in_browser_window", { urls: unique });
      return;
    } catch (error) {
      console.error("Could not open URLs in a browser window.", error);
      window.alert("เปิดแท็บทั้งหมดผ่านแอปเดสก์ท็อปไม่สำเร็จ กรุณาปิดแล้วเปิดแอปใหม่เพื่อโหลดคำสั่งล่าสุด");
      return;
    }
  }
}
