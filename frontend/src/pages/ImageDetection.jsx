import { useCallback, useEffect, useRef, useState } from "react";
import { Download, Image, ScanLine } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api, fileBody } from "../services/api";
import { BoundingBoxes, DetectionList, Upload, useObjectURL } from "../components/detection/Media";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";

const DEFAULT_THRESHOLD = .25;
const percentage = value => `${Math.round(value * 100)}%`;

export default function ImageDetection() {
  const { token, loading: accountLoading } = useAuth();
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [threshold, setThreshold] = useState(DEFAULT_THRESHOLD);
  const request = useRef(0);
  const preview = useObjectURL(file);
  const choose = useCallback(value => {
    request.current++;
    setFile(value);
    setResult(null);
    setPending(false);
    setError("");
  }, []);
  const detect = useCallback(async (image, minimumConfidence) => {
    const key = ++request.current;
    setPending(true); setError(""); setResult(null);
    try {
      const response = await api(`/detect/image?threshold=${minimumConfidence}`, { token, method: "POST", body: fileBody(image) });
      if (key === request.current) setResult({ ...response, threshold: minimumConfidence });
    } catch (cause) { if (key === request.current) setError(cause.message); }
    finally { if (key === request.current) setPending(false); }
  }, [token]);

  useEffect(() => {
    function paste(event) {
      const image = Array.from(event.clipboardData?.files ?? [])
        .find(item => item.type.startsWith("image/"));
      if (!image) return;
      event.preventDefault();
      choose(image);
      detect(image, threshold);
    }
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }, [choose, detect, threshold]);

  return <><PageHeading icon={Image} title="Nhận diện hình ảnh">
    Tải ảnh để nhận diện biển báo và tra cứu mã biển trong <Link to="/signs" className="text-link">danh mục</Link>.
    {!token && !accountLoading && <> <Link to="/login" state={{ from: "/image" }} className="text-link">Đăng nhập</Link> trước khi nhận diện để lưu vào lịch sử cá nhân.</>}
  </PageHeading>
    <section className="panel image-upload"><h2>Chọn ảnh</h2>
      <Upload accept="image/jpeg,image/png,image/webp,.jfif" file={file} onFile={choose} label="Kéo, thả hoặc dán ảnh vào đây" hint="JPEG, PNG, WebP · tối đa 10 MiB"/>
      <div className="detection-controls">
        <label className="range"><span>Độ tin cậy tối thiểu</span> <strong>{percentage(threshold)}</strong><input type="range" min=".05" max=".95" step=".05" value={threshold} onChange={event => setThreshold(Number(event.target.value))}/></label>
        <button className="btn primary" disabled={!file || pending} onClick={() => detect(file, threshold)}><ScanLine size={18}/>Nhận diện</button>
      </div>
    </section>
    <section className="panel results-panel" aria-labelledby="image-results-heading">
      <div className="panel-heading">
        <h2 id="image-results-heading">Kết quả nhận diện</h2>
        <div className="image-result-actions">
          {result?.mode === "mock" && <span className="chip">Giả lập</span>}
          {result?.annotated_image && (result.detections.length > 0 || result.unclassified?.length > 0) &&
            <a className="btn secondary" href={result.annotated_image} download="ket-qua.jpg"><Download size={17}/>Tải ảnh kết quả</a>}
        </div>
      </div>
      <ErrorMessage message={error}/>
      {preview ? <div className="image-comparison">
        <figure>
          <figcaption>Đầu vào</figcaption>
          <div className="media"><img src={preview} alt="Ảnh tải lên"/></div>
        </figure>
        <figure>
          <figcaption>Đầu ra</figcaption>
          {result ? <div className="media comparison-output">
            <img src={preview} alt="Ảnh kết quả với vị trí các biển báo"/>
            <BoundingBoxes {...result.image} detections={result.detections} unclassified={result.unclassified} detailed/>
          </div> : <div className="comparison-placeholder">
            {pending ? <Loading>Đang nhận diện…</Loading> : <p>Bấm Nhận diện để xem kết quả.</p>}
          </div>}
        </figure>
      </div> : <EmptyState>Tải ảnh lên để nhận diện biển báo.</EmptyState>}
      {result && <div className="image-result-summary" role="status">
        <dl>
          <dt>Số biển báo nhận diện được</dt>
          <dd>{result.detections.length}</dd>
        </dl>
        {result.unclassified?.length > 0 && <p>{result.unclassified.length} vùng viền xám chưa xác định được mã.</p>}
      </div>}
      {result?.detections.length > 0 && <DetectionList detections={result.detections} detailed/>}
      {result?.detections.length === 0 && !result.unclassified?.length && <>
        <EmptyState>Không tìm thấy biển báo đạt ngưỡng {percentage(result.threshold)}.</EmptyState>
        {result.threshold > DEFAULT_THRESHOLD && (
          <button type="button" className="btn secondary" onClick={() => {
            setThreshold(DEFAULT_THRESHOLD);
            detect(file, DEFAULT_THRESHOLD);
          }}>Thử lại ở ngưỡng {percentage(DEFAULT_THRESHOLD)}</button>
        )}
      </>}
      {result?.history_id && result.mode === "model" && <div className="actions">
        <Link className="text-link" to={`/history/${result.history_id}`}>Lượt nhận diện đã lưu</Link>
        <Link className="text-link" to="/dashboard">Xem thống kê cá nhân</Link>
      </div>}
    </section></>;
}
