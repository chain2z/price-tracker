import { ExternalLink } from "lucide-react";
import { openManyExternal } from "../lib/openExternal";

export default function OpenPagesButton({ urls }: { urls: string[] }) {
  const validUrls = urls.filter((url) => url.startsWith("http://") || url.startsWith("https://"));
  const handleClick = () => {
    if (validUrls.length === 0) return;
    const confirmed = window.confirm(`คุณแน่ใจหรือไม่ว่าต้องการเปิด ${validUrls.length} แท็บ?`);
    if (confirmed) openManyExternal(validUrls);
  };
  return (
    <button className="secondary-button" onClick={handleClick} disabled={validUrls.length === 0}>
      <ExternalLink size={16} />
      เปิดทั้งหมด
    </button>
  );
}
