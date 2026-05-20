export default function StoreStatusBadge({ status }: { status?: { status: string; message?: string | null } }) {
  if (!status) return null;

  const label =
    status.status === "success"
      ? "ข้อมูลจริง"
      : status.status === "no_products_found"
        ? "ไม่พบสินค้า"
        : status.status === "timeout"
          ? "หมดเวลา"
          : status.status === "adapter_blocked"
            ? "ร้านค้าบล็อก"
            : status.status === "loading"
              ? "กำลังโหลด"
              : status.status;

  return (
    <span className={`status-badge ${status.status === "success" ? "ok" : status.status === "loading" ? "loading" : "warn"}`} title={status.message ?? undefined}>
      {status.status === "loading" && <span className="loading-spinner mini" aria-hidden="true" />}
      {label}
    </span>
  );
}
