import { useEffect, useRef, useState } from "react";
import { Camera, Square } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { cameraUrl } from "../services/api";
import { BoundingBoxes, DetectionList } from "../components/detection/Media";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";

export default function CameraDetection() {
  const { token } = useAuth();
  const video = useRef();
  const session = useRef(null);
  const speakEnabled = useRef(false);
  const [speech, setSpeech] = useState(false);
  const [state, setState] = useState("off");
  const [result, setResult] = useState(null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  function release(current) {
    if (session.current !== current) return;
    session.current = null;
    clearTimeout(current.timer);
    current.stream?.getTracks().forEach(track => track.stop());
    current.socket?.close();
    window.speechSynthesis?.cancel();
  }
  useEffect(() => () => { if (session.current) release(session.current); }, []);

  function announce(items, current) {
    if (!speakEnabled.current || !window.speechSynthesis || window.speechSynthesis.speaking) return;
    const now = Date.now();
    const item = items.find(row => now - (current.announced.get(row.code) || 0) > 7000);
    if (!item) return;
    const text = new SpeechSynthesisUtterance(item.name);
    text.lang = "vi-VN";
    const voice = window.speechSynthesis.getVoices().find(value => value.lang.toLowerCase().startsWith("vi"));
    if (voice) text.voice = voice;
    current.announced.set(item.code, now);
    window.speechSynthesis.speak(text);
  }

  async function start() {
    if (!navigator.mediaDevices?.getUserMedia) { setError("Camera cần localhost hoặc một địa chỉ HTTPS."); return; }
    const current = { announced: new Map() };
    session.current = current;
    setState("starting"); setError(""); setNotice(""); setResult(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: { facingMode: "environment" }, audio: false });
      if (session.current !== current) { stream.getTracks().forEach(track => track.stop()); return; }
      current.stream = stream;
      video.current.srcObject = stream;
      await video.current.play();
      const surface = document.createElement("canvas");
      const socket = new WebSocket(cameraUrl());
      current.socket = socket;
      function sendFrame() {
        if (session.current !== current || current.stopping || socket.readyState !== WebSocket.OPEN) return;
        const feed = video.current;
        if (!feed.videoWidth) { current.timer = setTimeout(sendFrame, 120); return; }
        surface.width = Math.min(feed.videoWidth, 640);
        surface.height = Math.round(feed.videoHeight * surface.width / feed.videoWidth);
        surface.getContext("2d").drawImage(feed, 0, 0, surface.width, surface.height);
        surface.toBlob(blob => {
          if (blob && !current.stopping && socket.readyState === WebSocket.OPEN) socket.send(blob);
        }, "image/jpeg", .8);
      }
      socket.onopen = () => socket.send(JSON.stringify({token, threshold: .25}));
      socket.onmessage = event => {
        const response = JSON.parse(event.data);
        if (response.type === "done") {
          setNotice(response.history_id ? "Đã lưu phiên camera vào lịch sử." : "Đã tắt camera.");
          release(current); setState("off"); return;
        }
        if (response.type === "ready") { setState("live"); setNotice(response.mode === "mock" ? "Đang chạy giả lập." : "Camera đang nhận diện."); }
        if (response.type === "result") { setResult(response); announce(response.detections, current); }
        if (response.type === "error") setError(response.message);
        current.timer = setTimeout(sendFrame, 240);
      };
      socket.onclose = () => {
        if (session.current !== current) return;
        release(current); setState("off");
        if (!current.stopping) setError("Kết nối camera đã đóng. Kiểm tra phiên đăng nhập và thử lại.");
      };
    } catch {
      if (session.current === current) { release(current); setState("off"); setError("Không mở được camera. Kiểm tra quyền truy cập hoặc thiết bị."); }
    }
  }

  function stop() {
    const current = session.current;
    if (!current) return;
    if (current.socket?.readyState === WebSocket.OPEN) {
      current.stopping = true; clearTimeout(current.timer); setState("stopping");
      current.socket.send("stop");
      current.timer = setTimeout(() => { release(current); setState("off"); }, 3500);
    } else { release(current); setState("off"); }
  }
  return <><PageHeading icon={Camera} title="Camera trực tiếp">Nhận diện qua camera trình duyệt và tùy chọn đọc tên biển báo.</PageHeading>
    <div className="split-layout"><section className="panel"><h2>Camera</h2>
      <div className="media camera-media">
        <video ref={video} muted playsInline hidden={state === "off"}/>
        {state === "off" && <div className="camera-standby"><span className="drop-icon"><Camera size={25} aria-hidden="true"/></span>Camera đang tắt</div>}
        {result && state === "live" && <BoundingBoxes {...result}/>}
      </div>
      <div className="actions">{state === "off" ? <button className="btn primary" onClick={start}><Camera size={17}/>Bật camera</button>
        : <button className="btn secondary" onClick={stop} disabled={state === "stopping"}><Square size={16}/>Tắt camera</button>}
        <label className="check"><input type="checkbox" checked={speech} disabled={!window.speechSynthesis} onChange={event => {
          speakEnabled.current = event.target.checked; setSpeech(event.target.checked);
          if (!event.target.checked) window.speechSynthesis.cancel();
        }}/>Cảnh báo tiếng Việt</label>
      </div><p className="muted" role="status">{state === "starting" ? "Đang mở camera…" : notice}</p><ErrorMessage message={error}/>
      </section><section className="panel results-panel"><h2>Biển báo trong khung hình</h2>
        {result && <DetectionList detections={result.detections}/>}
        {!result && state === "live" && <Loading>Đang nhận khung hình…</Loading>}
        {!result && state !== "live" && <EmptyState>Kết quả sẽ xuất hiện khi camera nhận diện.</EmptyState>}
      </section>
    </div></>;
}
