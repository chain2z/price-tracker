import { ExternalLink } from "lucide-react";
import { openManyExternal } from "../lib/openExternal";

export default function OpenPagesButton({ urls }: { urls: string[] }) {
  const validUrls = urls.filter((url) => url.startsWith("http://") || url.startsWith("https://"));
  return (
    <button className="secondary-button" onClick={() => openManyExternal(validUrls)} disabled={validUrls.length === 0}>
      <ExternalLink size={16} />
      เปิดทั้งหมด
    </button>
  );
}
