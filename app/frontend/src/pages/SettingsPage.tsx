import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getSettings, getStores, updateSettings } from "../lib/api";
import { useUiStore } from "../stores/uiStore";

export default function SettingsPage() {
  const queryClient = useQueryClient();
  const { showToast } = useUiStore();
  const settings = useQuery({ queryKey: ["settings"], queryFn: getSettings });
  const stores = useQuery({ queryKey: ["stores"], queryFn: getStores });

  const mutation = useMutation({
    mutationFn: updateSettings,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["settings"] });
      showToast("บันทึกการตั้งค่าแล้ว", "success");
    }
  });

  const value = settings.data;

  return (
    <section className="page">
      <header className="page-header">
        <div>
          <h2>ตั้งค่า</h2>
          <p>ตำแหน่งโดยประมาณใช้เป็นบริบทให้ adapter ในอนาคตเท่านั้น</p>
        </div>
      </header>

      <div className="settings-grid">
        <div className="settings-panel">
          <h3>รอบการรีเฟรช</h3>
          <label className="field">
            <span>รอบการรีเฟรช</span>
            <select
              value={value?.refreshIntervalHours ?? "6"}
              onChange={(event) => mutation.mutate({ refreshIntervalHours: event.target.value })}
            >
              <option value="0">manual refresh</option>
              <option value="3">ทุก 3 ชั่วโมง</option>
              <option value="6">ทุก 6 ชั่วโมง</option>
              <option value="12">ทุก 12 ชั่วโมง</option>
              <option value="24">วันละครั้ง</option>
            </select>
          </label>
          <label className="field">
            <span>มุมมองเริ่มต้น</span>
            <select value={value?.defaultViewMode ?? "card"} onChange={(event) => mutation.mutate({ defaultViewMode: event.target.value })}>
              <option value="card">มุมมองการ์ด</option>
              <option value="table">มุมมองตาราง</option>
            </select>
          </label>
        </div>

        <div className="settings-panel">
          <h3>ตำแหน่งโดยประมาณ</h3>
          <label className="check-row">
            <input
              type="checkbox"
              checked={value?.useApproximateLocation === "true"}
              onChange={(event) => mutation.mutate({ useApproximateLocation: String(event.target.checked) })}
            />
            ใช้ตำแหน่งโดยประมาณ
          </label>
          <label className="field">
            <span>จังหวัด</span>
            <input value={value?.province ?? ""} onChange={(event) => mutation.mutate({ province: event.target.value })} />
          </label>
          <label className="field">
            <span>รหัสไปรษณีย์</span>
            <input value={value?.postalCode ?? ""} onChange={(event) => mutation.mutate({ postalCode: event.target.value })} />
          </label>
          <label className="field">
            <span>หมายเหตุ</span>
            <textarea value={value?.locationNote ?? ""} onChange={(event) => mutation.mutate({ locationNote: event.target.value })} />
          </label>
        </div>

        <div className="settings-panel">
          <h3>เปิดใช้ร้านค้า</h3>
          <div className="store-list">
            {(stores.data ?? []).map((store) => (
              <div key={store.slug} className="store-row">
                <span>{store.name}</span>
                <b>{store.adapterStatus}</b>
              </div>
            ))}
          </div>
          <button className="ghost-button" onClick={() => showToast("ล้างแคชฝั่งค้นหาเมื่อรีสตาร์ท backend", "info")}>ล้างแคช</button>
        </div>
      </div>
    </section>
  );
}
