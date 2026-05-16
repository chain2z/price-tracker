export default function StoreStatusBadge({ status }: { status?: { status: string; message?: string | null } }) {
  if (!status) return null;

  const label =
    status.status === "success"
      ? "ข้อมูลจริง"
      : status.status === "fallback_mock"
        ? "ใช้ข้อมูลสำรอง"
        : status.status === "loading"
          ? "กำลังโหลดข้อมูล"
          : status.status;

  return (
    <span className={`status-badge ${status.status === "success" ? "ok" : "warn"}`} title={status.message ?? undefined}>
      {label}
    </span>
  );
}
