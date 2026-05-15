export default function StoreStatusBadge({ status }: { status?: { status: string; message?: string | null } }) {
  if (!status) return null;
  const label = status.status === "success" ? "สำเร็จ" : status.status;
  return <span className={`status-badge ${status.status === "success" ? "ok" : "warn"}`}>{label}</span>;
}
