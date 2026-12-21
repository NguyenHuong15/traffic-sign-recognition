import { useState } from "react";
import { api, fileBody } from "../../services/api";
import { ErrorMessage } from "../common/Feedback";
import SignImageInput from "./SignImageInput";

export default function SignImageEditor({ sign, token, onSaved }) {
  const [editing, setEditing] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [saved, setSaved] = useState(false);

  async function save(event) {
    event.preventDefault();
    if (saving) return;
    const image = new FormData(event.currentTarget).get("artwork");
    setSaving(true);
    setError("");
    try {
      const updated = await api(`/admin/signs/${sign.id}/image`, { token, method: "PUT", body: fileBody(image) });
      setEditing(false);
      setSaved(true);
      onSaved(updated);
    } catch (cause) {
      setError(cause.message);
    } finally {
      setSaving(false);
    }
  }

  if (!editing) return <div className="actions">
    <button type="button" className="btn secondary" onClick={() => { setEditing(true); setSaved(false); }}>
      {sign.image_url ? "Đổi ảnh minh họa" : "Thêm ảnh minh họa"}
    </button>
    {saved && <small role="status">Đã lưu ảnh.</small>}
  </div>;

  return <form className="form" onSubmit={save}>
    <SignImageInput required disabled={saving}/>
    <ErrorMessage message={error}/>
    <div className="actions">
      <button className="btn primary" disabled={saving}>{saving ? "Đang lưu…" : "Lưu ảnh"}</button>
      <button type="button" className="btn ghost" disabled={saving} onClick={() => { setEditing(false); setError(""); }}>Hủy</button>
    </div>
  </form>;
}
