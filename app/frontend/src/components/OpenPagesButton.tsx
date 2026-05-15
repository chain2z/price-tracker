import { ExternalLink } from "lucide-react";
import { openManyExternal } from "../lib/openExternal";

export default function OpenPagesButton({ urls }: { urls: string[] }) {
  return (
    <button className="secondary-button" onClick={() => openManyExternal(urls)}>
      <ExternalLink size={16} />
      เปิดทั้งหมด
    </button>
  );
}
