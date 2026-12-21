import { useState } from "react";
import { Clock3 } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { api } from "../services/api";
import { useAuth } from "../contexts/AuthContext";
import { useResource } from "../hooks/useResource";
import { ConfirmDialog, EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";
import { DetectionList } from "../components/detection/Media";

export const sources = { image: "Hình ảnh", video: "Video", camera: "Camera" };
const localTime = timestamp => new Date(timestamp).toLocaleString("vi-VN");

export function History() {
  const { token } = useAuth();
  const [source, setSource] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [offset, setOffset] = useState(0);
  const [revision, setRevision] = useState(0);
  const [removeError, setRemoveError] = useState("");
  const query = new URLSearchParams({ offset, limit: 20 });
  if (source) query.set("source", source);
  if (start) query.set("start", start);
  if (end) query.set("end", end);
  const { data, loading, error } = useResource(`/history?${query}`, token, revision);
  async function remove(id) {
    try { await api(`/history/${id}`, { token, method: "DELETE" }); setRevision(revision + 1); setRemoveError(""); }
    catch (cause) { setRemoveError(cause.message); }
  }
  return <><PageHeading icon={Clock3} title="Lịch sử nhận diện">Xem và quản lý các lượt nhận diện của bạn.</PageHeading>
    <section className="panel filters"><label>Nguồn<select value={source} onChange={event => { setSource(event.target.value); setOffset(0); }}>
      <option value="">Tất cả</option>{Object.entries(sources).map(([key, value]) => <option key={key} value={key}>{value}</option>)}</select></label>
      <label>Từ ngày<input type="date" value={start} onChange={event => { setStart(event.target.value); setOffset(0); }}/></label>
      <label>Đến ngày<input type="date" value={end} onChange={event => { setEnd(event.target.value); setOffset(0); }}/></label></section>
    <ErrorMessage message={removeError || error}/>{loading && <Loading/>}
    {data?.length ? <div className="panel table-scroll"><table><thead><tr><th>Tệp</th><th>Nguồn</th><th>Thời gian</th><th>Biển báo</th><th></th></tr></thead>
      <tbody>{data.map(row => <tr key={row.id}><td><Link className="text-link" to={`/history/${row.id}`}>{row.filename}</Link></td>
        <td><span className="chip">{sources[row.source]}</span></td><td>{localTime(row.created_at)}</td><td>{row.count}</td>
        <td><ConfirmDialog label="Xóa lượt này" onConfirm={() => remove(row.id)}/></td></tr>)}</tbody></table></div>
      : data && <EmptyState>Chưa có lượt nhận diện.</EmptyState>}
    {(offset > 0 || data?.length === 20) && <div className="actions"><button className="btn secondary" disabled={!offset} onClick={() => setOffset(offset - 20)}>Trang trước</button>
      <button className="btn secondary" disabled={data?.length !== 20} onClick={() => setOffset(offset + 20)}>Trang sau</button></div>}
  </>;
}

export function HistoryDetail() {
  const { id } = useParams(); const { token } = useAuth();
  const { data, loading, error } = useResource(`/history/${id}`, token);
  return <><Link to="/history" className="back-link">← Lịch sử nhận diện</Link><ErrorMessage message={error}/>{loading && <Loading/>}
    {data && <section className="panel"><PageHeading icon={Clock3} title={data.filename}>{sources[data.source]} · {localTime(data.created_at)}{data.mode === "mock" && " · Giả lập"}</PageHeading>
      <DetectionList detections={data.detections}/></section>}</>;
}
