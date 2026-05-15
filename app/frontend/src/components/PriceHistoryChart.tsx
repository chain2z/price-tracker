import { Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { formatBaht } from "../lib/format";
import type { PriceSnapshot } from "../lib/types";

export default function PriceHistoryChart({ data }: { data: PriceSnapshot[] }) {
  const chartData = data.map((item) => ({
    date: new Date(item.fetchedAt).toLocaleDateString("th-TH"),
    price: item.price
  }));

  return (
    <div className="chart-panel">
      <ResponsiveContainer width="100%" height={280}>
        <LineChart data={chartData}>
          <XAxis dataKey="date" />
          <YAxis tickFormatter={(value) => `${value}`} width={60} />
          <Tooltip formatter={(value) => formatBaht(Number(value))} />
          <Line type="monotone" dataKey="price" stroke="#0f766e" strokeWidth={3} dot={{ r: 4 }} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
