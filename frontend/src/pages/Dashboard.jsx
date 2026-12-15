import { Chart as ChartJS, CategoryScale, LinearScale, BarElement, Tooltip } from "chart.js";
import { Bar } from "react-chartjs-2";
import { useAuth } from "../contexts/AuthContext";
import { useResource } from "../hooks/useResource";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import { sources } from "./History";

ChartJS.register(CategoryScale, LinearScale, BarElement, Tooltip);

export default function Dashboard({ admin = false }) {
  const { token } = useAuth();
  const { data, error, loading } = useResource(admin ? "/admin/statistics" : "/statistics", token);
  return <><h1>{admin ? "Bảng quản trị" : "Thống kê cá nhân"}</h1><p className="lead">{admin ? "Tổng hợp dữ liệu của hệ thống." : "Tổng hợp từ lịch sử nhận diện của bạn."}</p>
    <ErrorMessage message={error}/>{loading && <Loading/>}
    {data && <><div className="tool-grid metrics">{(admin ? [["Tài khoản", data.users], ["Biển trong danh mục", data.catalog]] : []).concat([["Lượt nhận diện", data.sessions], ["Biển đã lưu", data.signs]]).map(([key,value]) =>
      <div className="panel" key={key}><span>{key}</span><strong>{value}</strong></div>)}</div>
      <div className="split-layout"><section className="panel"><h2>Lượt nhận diện theo ngày</h2>
        {data.series.length ? <Bar aria-label="Lượt nhận diện theo ngày" role="img" data={{ labels: data.series.map(row => row.date),
          datasets: [{ label: "Lượt nhận diện", data: data.series.map(row => row.count), backgroundColor: "#167966", borderRadius: 6 }] }}
          options={{ responsive:true, scales: { y: { beginAtZero:true, ticks: { precision:0 } } } }}/> : <EmptyState/>}
        <div className="actions">{Object.entries(data.sources).map(([key, value]) => <span className="chip" key={key}>{sources[key]} · {value}</span>)}</div>
      </section><section className="panel"><h2>Biển báo gặp nhiều nhất</h2>
        {data.top.length ? <ol className="ranking">{data.top.map(row => <li key={row.code}><span>{row.name} <small>{row.code}</small></span><strong>{row.count}</strong></li>)}</ol> : <EmptyState/>}
      </section></div></>}
  </>;
}
