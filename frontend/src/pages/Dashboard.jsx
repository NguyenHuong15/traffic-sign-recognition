import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";
import { Link } from "react-router-dom";
import { ChartColumn, Layers, ScanLine, ShieldCheck, Tags, Users } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useResource } from "../hooks/useResource";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";
import { sources } from "./History";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

const ticks = { color: "#a3bdb3", font: { family: "Manrope, sans-serif" } };
const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  animation: false,
  scales: {
    x: { ticks, grid: { display: false }, border: { color: "#2e4940" } },
    y: { beginAtZero: true, ticks: { ...ticks, precision: 0 }, grid: { color: "#203831" }, border: { display: false } },
  },
  plugins: {
    tooltip: { backgroundColor: "#182b24", titleColor: "#eaf8f2", bodyColor: "#bbd6ca", borderColor: "#46675b", borderWidth: 1, padding: 12 },
  },
};

export default function Dashboard({ admin = false }) {
  const { token } = useAuth();
  const { data, error, loading } = useResource(admin ? "/admin/statistics" : "/statistics", token);
  return <><PageHeading icon={admin ? ShieldCheck : ChartColumn} title={admin ? "Bảng quản trị" : "Thống kê cá nhân"}>
    {admin ? "Tổng hợp dữ liệu của hệ thống." : "Tổng hợp từ lịch sử nhận diện của bạn."}
  </PageHeading>
    <ErrorMessage message={error}/>{loading && <Loading/>}
    {data && <><div className="metrics">{(admin ? [["Tài khoản", data.users, Users], ["Biển trong danh mục", data.catalog, Layers]] : [])
      .concat([["Lượt nhận diện", data.sessions, ScanLine], ["Biển đã lưu", data.signs, Tags]]).map(([label, value, Icon]) =>
        <div className="panel metric" key={label}>
          <span className="tool-icon"><Icon size={21} aria-hidden="true"/></span><div><span>{label}</span><strong>{value}</strong></div>
        </div>)}</div>
      {!admin && data.sessions === 0 ? <section className="panel">
        <EmptyState>Chưa có lượt nhận diện đã lưu để thống kê.</EmptyState>
        <Link className="btn secondary" to="/image">Nhận diện hình ảnh</Link>
      </section> : <div className="split-layout"><section className="panel"><h2>Lượt nhận diện theo ngày</h2>
        {data.series.length ? <div className="chart-frame"><Bar aria-label="Lượt nhận diện theo ngày" role="img"
          data={{ labels: data.series.map(row => row.date), datasets: [{ label: "Lượt nhận diện", data: data.series.map(row => row.count),
            backgroundColor: "#55e8bd", hoverBackgroundColor: "#86ffda", borderRadius: 6, maxBarThickness: 50 }] }}
          options={chartOptions}/></div> : <EmptyState/>}
        <div className="actions">{Object.entries(data.sources).map(([key, value]) => <span className="chip" key={key}>{sources[key]} · {value}</span>)}</div>
      </section><section className="panel"><h2>Biển báo gặp nhiều nhất</h2>
        {data.top.length ? <ol className="ranking">{data.top.map(row => <li key={row.code}><span>{row.name} <small>{row.code}</small></span><strong>{row.count}</strong></li>)}</ol> : <EmptyState/>}
      </section></div>}</>}
  </>;
}
