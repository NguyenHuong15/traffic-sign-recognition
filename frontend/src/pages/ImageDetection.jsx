import { useRef, useState } from "react";
import { Download, ScanLine } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { api, fileBody } from "../services/api";
import { BoundingBoxes, DetectionList, Upload, useObjectURL } from "../components/detection/Media";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";

const DEFAULT_THRESHOLD = .25;
const percentage = value => `${Math.round(value * 100)}%`;

export default function ImageDetection() {
  const { token } = useAuth();
  const [file, setFile] = useState(null);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  const [threshold, setThreshold] = useState(DEFAULT_THRESHOLD);
  const request = useRef(0);
  const preview = useObjectURL(file);
  function choose(value) { request.current++; setFile(value); setResult(null); setPending(false); setError(""); }
  async function detect(minimumConfidence) {
    const key = ++request.current;
    setPending(true); setError(""); setResult(null);
    try {
      const response = await api(`/detect/image?threshold=${minimumConfidence}`, { token, method: "POST", body: fileBody(file) });
      if (key === request.current) setResult({ ...response, threshold: minimumConfidence });
    } catch (cause) { if (key === request.current) setError(cause.message); }
    finally { if (key === request.current) setPending(false); }
  }
  return <><h1>Nhận diện hình ảnh</h1><p className="lead">Tải ảnh biển báo để xem vị trí, tên và độ tin cậy.</p>
    <div className="split-layout"><section className="panel"><h2>Ảnh đầu vào</h2>
      <Upload accept="image/jpeg,image/png,image/webp,.jfif" file={file} onFile={choose} label="Kéo và thả ảnh vào đây" hint="JPEG, PNG, WebP · tối đa 10 MiB"/>
      {preview && <div className="media"><img src={preview} alt="Ảnh tải lên"/>{result && <BoundingBoxes {...result.image} detections={result.detections}/>}</div>}
      <label className="range">Độ tin cậy tối thiểu <strong>{percentage(threshold)}</strong><input type="range" min=".05" max=".95" step=".05" value={threshold} onChange={event => setThreshold(Number(event.target.value))}/></label>
      <button className="btn primary" disabled={!file || pending} onClick={() => detect(threshold)}><ScanLine size={18}/>Nhận diện</button>
    </section><section className="panel"><div className="panel-heading"><h2>Kết quả</h2>{result?.mode === "mock" && <span className="chip">Giả lập</span>}</div>
      <ErrorMessage message={error}/>{pending && <Loading/>}
      {result?.detections.length > 0 && <>
        <DetectionList detections={result.detections}/>
        {result.annotated_image && <a className="btn secondary" href={result.annotated_image} download="ket-qua.jpg"><Download size={17}/>Tải ảnh kết quả</a>}
      </>}
      {result?.detections.length === 0 && <>
        <EmptyState>Không tìm thấy biển báo đạt ngưỡng {percentage(result.threshold)}.</EmptyState>
        {result.threshold > DEFAULT_THRESHOLD && (
          <button type="button" className="btn secondary" onClick={() => {
            setThreshold(DEFAULT_THRESHOLD);
            detect(DEFAULT_THRESHOLD);
          }}>Thử lại ở ngưỡng {percentage(DEFAULT_THRESHOLD)}</button>
        )}
      </>}
      {!result && !pending && !error && <EmptyState>Kết quả sẽ xuất hiện sau khi nhận diện.</EmptyState>}
    </section></div></>;
}
