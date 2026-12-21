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
    <UploadCloud size={30}/>
    <strong>{file ? file.name : label}</strong>
    <span className="muted">{hint}</span>
    <input type="file" accept={accept} ref={input} onChange={event => {
      if (event.target.files[0]) onFile(event.target.files[0]);
      event.target.value = "";
    }} hidden/>
    <button type="button" className="btn secondary" onClick={() => input.current.click()}>Chọn tệp</button>
  </div>;
}

export function BoundingBoxes({ width, height, detections }) {
  if (!width || !height) return null;
  return <div className="boxes" aria-hidden="true">{detections.map((item, index) => {
    const [left, top, right, bottom] = item.box;
    return <div className="bbox" key={index} style={{
      left: `${100 * left / width}%`, top: `${100 * top / height}%`,
      width: `${100 * (right-left) / width}%`, height: `${100 * (bottom-top) / height}%`
    }}><span>{item.code}</span></div>;
  })}</div>;
}

export function DetectionList({ detections }) {
  if (!detections.length) return <EmptyState>Không tìm thấy biển báo đạt ngưỡng.</EmptyState>;
  return <div className="results-list">{detections.map((item, index) => <article className="sign-result" key={index}>
    <span className="chip">{item.code}</span><div><strong>{item.name}</strong>{item.category && <small>{item.category}</small>}
    {item.meaning && item.meaning !== item.name && <p>{item.meaning}</p>}</div>
    <span className="confidence">{Math.round(item.score * 100)}%</span>
  </article>)}</div>;
}
