import { useMutation } from "@tanstack/react-query";
import { Moon, RotateCcw, Sun, Trash2 } from "lucide-react";
import { clearSearchCache } from "../lib/api";
import { useUiStore, type FontSize } from "../stores/uiStore";

const fontSizes: { value: FontSize; label: string }[] = [
  { value: "small", label: "เล็ก" },
  { value: "normal", label: "ปกติ" },
  { value: "large", label: "ใหญ่" }
];

export default function SettingsPage() {
  const {
    theme,
    setTheme,
    fontSize,
    setFontSize,
    viewMode,
    setViewMode,
    defaultTopK,
    setDefaultTopK,
    resetPreferences,
    showToast
  } = useUiStore();

  const clearCacheMutation = useMutation({
    mutationFn: clearSearchCache,
    onSuccess: (payload) => showToast(`ล้างแคชแล้ว ${payload.cleared} รายการ`, "success"),
    onError: () => showToast("ล้างแคชค้นหาไม่สำเร็จ", "error")
  });

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>ตั้งค่า</h2>
          <p>ปรับแต่งการแสดงผลและการทำงานของแอป — ค่าที่ตั้งไว้จะถูกบันทึกอัตโนมัติ</p>
        </div>
      </header>

      <div className="settings-list">
        <div className="settings-row">
          <div className="settings-row-text">
            <h4>โหมดกลางคืน</h4>
            <p>สลับธีมเป็นสีเข้มเพื่อลดแสงจ้าในห้องมืด</p>
          </div>
          <div className="settings-row-control">
            <Sun size={16} />
            <label className="toggle-switch">
              <input
                type="checkbox"
                checked={theme === "dark"}
                onChange={(event) => setTheme(event.target.checked ? "dark" : "light")}
              />
              <span />
            </label>
            <Moon size={16} />
          </div>
        </div>

        <div className="settings-row">
          <div className="settings-row-text">
            <h4>ขนาดตัวอักษร</h4>
            <p>เลือกขนาดตัวอักษรของทั้งแอป</p>
          </div>
          <div className="settings-row-control segmented">
            {fontSizes.map((option) => (
              <button
                key={option.value}
                type="button"
                className={fontSize === option.value ? "active" : ""}
                onClick={() => setFontSize(option.value)}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>

        <div className="settings-row">
          <div className="settings-row-text">
            <h4>มุมมองผลการค้นหาเริ่มต้น</h4>
            <p>เลือกว่าจะเปิดหน้าค้นหาเป็นแบบการ์ดหรือตาราง</p>
          </div>
          <div className="settings-row-control segmented">
            <button
              type="button"
              className={viewMode === "card" ? "active" : ""}
              onClick={() => setViewMode("card")}
            >
              การ์ด
            </button>
            <button
              type="button"
              className={viewMode === "table" ? "active" : ""}
              onClick={() => setViewMode("table")}
            >
              ตาราง
            </button>
          </div>
        </div>

        <div className="settings-row">
          <div className="settings-row-text">
            <h4>จำนวนผลลัพธ์ต่อร้านเริ่มต้น</h4>
            <p>กำหนดจำนวนสินค้าที่จะดึงจากแต่ละร้านในการค้นหาครั้งใหม่</p>
          </div>
          <div className="settings-row-control">
            <select
              value={defaultTopK}
              onChange={(event) => setDefaultTopK(Number(event.target.value))}
              style={{ width: 96 }}
            >
              {[1, 2, 3, 5, 8, 10].map((value) => (
                <option key={value} value={value}>{value}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="settings-row">
          <div className="settings-row-text">
            <h4>ล้างแคชการค้นหา</h4>
            <p>ลบผลลัพธ์การค้นหาที่แคชไว้บนเซิร์ฟเวอร์ ใช้เมื่อราคาเปลี่ยนแล้วยังเห็นค่าเดิม</p>
          </div>
          <div className="settings-row-control">
            <button
              className="secondary-button"
              type="button"
              onClick={() => clearCacheMutation.mutate()}
              disabled={clearCacheMutation.isPending}
            >
              <Trash2 size={16} />
              {clearCacheMutation.isPending ? "กำลังล้าง" : "ล้างแคช"}
            </button>
          </div>
        </div>

        <div className="settings-row">
          <div className="settings-row-text">
            <h4>เกี่ยวกับ</h4>
            <p>
              Price Tracker · เวลาทุกรายการแสดงเป็นเวลาประเทศไทย (GMT+7) ·
              ค่าตั้งค่าถูกเก็บไว้ในเบราว์เซอร์ของคุณเท่านั้น
            </p>
          </div>
        </div>
      </div>

      <div className="settings-footer">
        <button
          className="danger-button"
          type="button"
          onClick={() => {
            if (window.confirm("คืนค่าทั้งหมดกลับเป็นค่าเริ่มต้น?")) {
              resetPreferences();
              showToast("คืนค่าตั้งค่าเรียบร้อยแล้ว", "success");
            }
          }}
        >
          <RotateCcw size={15} />
          คืนค่าตั้งค่าเริ่มต้น
        </button>
      </div>
    </section>
  );
}
