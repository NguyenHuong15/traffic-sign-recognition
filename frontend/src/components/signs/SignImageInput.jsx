import { useState } from "react";
import { ImagePlus } from "lucide-react";
import { useObjectURL } from "../detection/Media";

export default function SignImageInput({ required = false, disabled = false }) {
  const [file, setFile] = useState(null);
  const preview = useObjectURL(file);

  return <label>
    Hình ảnh biển báo
    <span className="sign-file">
      <span className="btn secondary" aria-hidden="true"><ImagePlus size={15}/>Chọn ảnh</span>
      <span className="sign-file-name" aria-hidden="true">{file?.name || "Chưa chọn tệp"}</span>
      <input type="file" name="artwork" accept="image/jpeg,image/png,image/webp" aria-label="Hình ảnh biển báo"
        required={required} disabled={disabled} onChange={event => setFile(event.target.files[0] ?? null)}/>
    </span>
    <small>JPEG, PNG hoặc WebP</small>
    {preview && <img className="sign-image-preview" src={preview} alt="Xem trước ảnh biển báo"/>}
  </label>;
}
