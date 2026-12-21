import { UploadCloud } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { EmptyState } from "../common/Feedback";

export function useObjectURL(blob) {
  const [url, setUrl] = useState("");
  useEffect(() => {
    if (!blob) { setUrl(""); return; }
    const objectURL = URL.createObjectURL(blob);
    setUrl(objectURL);
    return () => URL.revokeObjectURL(objectURL);
  }, [blob]);
  return url;
}

export function Upload({ accept, file, onFile, label, hint }) {
  const input = useRef();
  const [hover, setHover] = useState(false);
  return <div className={`drop ${hover ? "dragging" : ""}`} onDragOver={event => { event.preventDefault(); setHover(true); }}
    onDragLeave={() => setHover(false)} onDrop={event => { event.preventDefault(); setHover(false); if (event.dataTransfer.files[0]) onFile(event.dataTransfer.files[0]); }}>
    <span className="drop-icon"><UploadCloud size={25} aria-hidden="true"/></span>
    <strong>{file ? file.name : label}</strong>
    <span className="muted">{hint}</span>
    <input type="file" accept={accept} ref={input} onChange={event => {
      if (event.target.files[0]) onFile(event.target.files[0]);
      event.target.value = "";
    }} hidden/>
    <button type="button" className="btn secondary" onClick={() => input.current.click()}>Chọn tệp</button>
  </div>;
}

const confidence = score => `${Math.round(score * 100)}%`;

export function BoundingBoxes({ width, height, detections, unclassified = [], detailed = false }) {
  if (!width || !height) return null;
  const items = [...unclassified.map(box => ({ box })), ...detections];
  return <div className="boxes" aria-hidden="true">{items.map((item, index) => {
    const [left, top, right, bottom] = item.box;
    const alignRight = left > width - right;
    let badge = item.code;
    if (item.code && detailed) {
      const number = index - unclassified.length + 1;
      badge = detections.length > 6 ? number : `${number} · ${item.name} — ${confidence(item.score)}`;
    }
    return <div className={item.code ? "bbox" : "bbox bbox-unclassified"} key={index} style={{
      left: `${100 * left / width}%`, top: `${100 * top / height}%`,
      width: `${100 * (right - left) / width}%`, height: `${100 * (bottom - top) / height}%`,
      "--label-space": 100 * (alignRight ? right : width - left) / width,
    }}>{item.code && <span className={detailed ? "bbox-label" : undefined}
      data-align={detailed && alignRight ? "right" : undefined}
      data-inside={detailed && top / height < .1 ? "true" : undefined}>{badge}</span>}</div>;
  })}</div>;
}

export function DetectionList({ detections, detailed = false }) {
  if (!detections.length) return <EmptyState>Không tìm thấy biển báo đạt ngưỡng.</EmptyState>;
  return <div className="results-list">{detections.map((item, index) => <article className="sign-result" key={index}>
    <div className="sign-result-id">
      {detailed && <span className="sign-result-number" aria-label={`Biển số ${index + 1}`}>{index + 1}</span>}
      <span className="chip code">{item.code}</span>
    </div>
    <div><strong>{item.name}</strong>{item.category && <small>{item.category}</small>}
      {detailed ? <dl className="sign-result-details">
        <div><dt>Vị trí (trái, trên, phải, dưới)</dt><dd>{item.box.join(", ")} px</dd></div>
        <div><dt>Ý nghĩa</dt><dd>{item.meaning || "Chưa có trong cơ sở dữ liệu."}</dd></div>
      </dl> : item.meaning && item.meaning !== item.name && <p>{item.meaning}</p>}
    </div>
    <div className={detailed ? "sign-result-score" : undefined}>
      {detailed && <small>Độ tin cậy</small>}
      <span className="confidence">{confidence(item.score)}</span>
    </div>
  </article>)}</div>;
}
