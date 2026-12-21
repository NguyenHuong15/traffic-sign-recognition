import { useEffect, useState } from "react";
import { Download, Video } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { api, fileBody } from "../services/api";
import { DetectionList, Upload, useObjectURL } from "../components/detection/Media";
import { EmptyState, ErrorMessage } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";

export default function VideoDetection() {
  const { token } = useAuth();
  const [file, setFile] = useState(null);
  const [job, setJob] = useState(null);
  const [pending, setPending] = useState(false);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const preview = useObjectURL(file);
  const output = useObjectURL(result);
  const busy = pending || job?.status === "queued" || job?.status === "running";

  useEffect(() => {
    if (!job || !["queued", "running"].includes(job.status)) return;
    const controller = new AbortController();
    let timer;
    async function poll() {
      try {
        const state = await api(`/detect/video/${job.id}`, { token, signal: controller.signal });
        if (controller.signal.aborted) return;
        setJob(state);
        if (state.status === "done") {
          const blob = await api(`/detect/video/${job.id}/download`, { token, raw: true, signal: controller.signal });
          if (!controller.signal.aborted) setResult(blob);
        } else if (state.status === "failed") setError(state.error);
        else timer = window.setTimeout(poll, 900);
      } catch (cause) {
        if (!controller.signal.aborted) { setError(cause.message); setJob(null); }
      }
    }
    timer = window.setTimeout(poll, 300);
    return () => { clearTimeout(timer); controller.abort(); };
  }, [job?.id, token]);

  async function submit() {
    setPending(true); setError(""); setResult(null);
    try { setJob(await api("/detect/video", { token, method: "POST", body: fileBody(file) })); }
    catch (cause) { setError(cause.message); }
    finally { setPending(false); }
  }
  return <><PageHeading icon={Video} title="Nhận diện video">Xử lý video và lưu kết quả vào lịch sử cá nhân.</PageHeading>
    <div className="split-layout"><section className="panel"><h2>Video đầu vào</h2>
      {busy ? <p>{file?.name}</p> : <Upload accept="video/*,.mkv" file={file} onFile={value => { setFile(value); setJob(null); setResult(null); setError(""); }} label="Kéo và thả video" hint="MP4, MOV, AVI, WebM, MKV · tối đa 80 MiB và 120 giây"/>}
      {preview && <video controls src={preview}/>}
      <button className="btn primary" disabled={!file || busy} onClick={submit}><Video size={17}/>Nhận diện video</button></section>
      <section className="panel results-panel"><h2>Kết quả</h2><ErrorMessage message={error}/>
        {!busy && !error && job?.status !== "done" && <EmptyState>Video đã xử lý sẽ hiển thị ở đây.</EmptyState>}
        {busy && <div className="job-progress" role="status"><p>{pending ? "Đang tải lên…" : job.status === "queued" ? "Đang đợi xử lý…" : `Đã xử lý ${job.progress}%`}</p><progress value={job?.progress || 0} max="100"/></div>}
        {output && <><video controls src={output}/><a href={output} download="ket-qua.mp4" className="btn secondary"><Download size={17}/>Tải video kết quả</a></>}
        {job?.status === "done" && <DetectionList detections={job.detections}/>}
      </section></div></>;
}
