import { openUrl } from "@tauri-apps/plugin-opener";

import { getApiBase, isTauriRuntime } from "./runtime";

function isHttpUrl(url: string): boolean {
  return url.startsWith("http://") || url.startsWith("https://");
}

async function backendOpenUrls(urls: string[]): Promise<boolean> {
  try {
    const base = await getApiBase();
    const response = await fetch(`${base}/api/shell/open-urls`, {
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

async function openOne(url: string): Promise<boolean> {
  if (isTauriRuntime()) {
    try {
      await openUrl(url);
      return true;
    } catch (error) {
      console.error("Tauri plugin-opener failed", error);
      return false;
    }
  }
  const opened = window.open(url, "_blank", "noopener,noreferrer");
  return Boolean(opened);
}

export async function openExternal(url: string): Promise<void> {
  if (!isHttpUrl(url)) return;
  if (await openOne(url)) return;
  // Tauri plugin failed AND window.open failed — last-ditch: ask the backend
  // to spawn the URL via the OS shell.
  await backendOpenUrls([url]);
}

export async function openManyExternal(urls: string[]): Promise<void> {
  const unique = Array.from(new Set(urls.filter(isHttpUrl)));
  if (unique.length === 0) return;
  if (unique.length > 10 && !window.confirm(`กำลังจะเปิด ${unique.length} แท็บ ต้องการดำเนินการต่อหรือไม่?`)) {
    return;
  }

  if (isTauriRuntime()) {
    let allOk = true;
    for (const url of unique) {
      try {
        await openUrl(url);
      } catch (error) {
        console.error("Tauri plugin-opener failed for", url, error);
        allOk = false;
        break;
      }
    }
    if (allOk) return;
    // Some failed — try the backend so the user still gets the tabs.
  }

  const ok = await backendOpenUrls(unique);
  if (ok) return;

  // Browser fallback: synthetic <a target=_blank> clicks. Browsers may block
  // all but the first.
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
