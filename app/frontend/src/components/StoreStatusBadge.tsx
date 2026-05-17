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
          ? "กำลังโหลดข้อมูล"
          : status.status;

  return (
    <span className={`status-badge ${status.status === "success" ? "ok" : "warn"}`} title={status.message ?? undefined}>
      {label}
    </span>
  );
}
