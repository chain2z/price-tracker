// All time formatting is anchored to Bangkok (GMT+7) regardless of the
// user's machine timezone — the app tracks Thai retail prices and timestamps
// stored on the backend are UTC, so showing them in local-Bangkok is what
// users expect.
const BANGKOK_TZ = "Asia/Bangkok";

export function formatBaht(value?: number | null): string {
  if (value === null || value === undefined || value <= 0) return "ไม่ทราบ";
  return new Intl.NumberFormat("th-TH", {
    style: "currency",
    currency: "THB",
    maximumFractionDigits: 0
  }).format(value);
}

export function formatDateTime(value?: string | null): string {
  if (!value) return "-";
  return new Intl.DateTimeFormat("th-TH", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: BANGKOK_TZ
  }).format(new Date(value));
}

export function formatDate(value?: string | null): string {
  if (!value) return "-";
  return new Intl.DateTimeFormat("th-TH", {
    dateStyle: "medium",
    timeZone: BANGKOK_TZ
  }).format(new Date(value));
}

export function availabilityLabel(value: string): string {
  if (value === "in_stock") return "มีสินค้า";
  if (value === "out_of_stock") return "สินค้าหมด";
  return "ไม่ทราบสถานะ";
}

export function deliveryLabel(value?: number | null, status?: string): string {
  if (status === "not_supported") return "ร้านค้านี้ไม่รองรับข้อมูลค่าส่ง";
  if (value === null || value === undefined) return "ไม่ทราบค่าจัดส่ง";
  return formatBaht(value);
}

export function discountPercent(current?: number | null, original?: number | null): number | null {
  if (current == null || original == null) return null;
  if (current <= 0 || original <= 0 || original <= current) return null;
  return Math.round(((original - current) / original) * 100);
}
