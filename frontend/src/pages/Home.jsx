import { ArrowRight, BookOpen, Camera, ImagePlus, LockKeyhole, Video } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

const tools = [
  { path: "/image", title: "Hình ảnh", detail: "Tải ảnh, xem và tải kết quả đã đánh dấu.", icon: ImagePlus },
  { path: "/video", title: "Video", detail: "Xử lý các khung hình và tải video đã đánh dấu.", icon: Video, requiresAccount: true },
  { path: "/camera", title: "Camera trực tiếp", detail: "Nhận diện từng khung và bật cảnh báo tiếng Việt.", icon: Camera, requiresAccount: true },
];

export default function Home() {
  const { user } = useAuth();
  return <>
    <section className="hero" aria-labelledby="home-title">
      <div className="hero-copy">
        <p className="hero-region">Biển báo Việt Nam</p>
        <h1 id="home-title">Nhận diện <span className="hero-title-accent">biển báo <span>giao thông</span></span></h1>
        <p className="hero-description">Phát hiện biển báo từ ảnh, video và camera. Xem mã biển, ý nghĩa và độ tin cậy.</p>
        <div className="actions">
          <Link to="/image" className="btn primary">Nhận diện ảnh <ArrowRight size={18}/></Link>
          <Link to="/signs" className="btn secondary"><BookOpen size={18}/>Tra cứu biển báo</Link>
        </div>
      </div>
    </section>
    <section className="section" aria-labelledby="source-title">
      <h2 id="source-title" className="section-title">Chọn nguồn nhận diện</h2>
      <div className="tool-grid">
        {tools.map(({ path, title, detail, icon: Icon, requiresAccount }) => {
          const loginRequired = requiresAccount && !user;
          return <Link to={path} className="tool-card" key={path}>
            <span className="tool-icon"><Icon size={23} aria-hidden="true"/></span>
            <h3>{title}</h3>
            <p>{detail}</p>
            {loginRequired
              ? <span className="tool-access"><LockKeyhole size={14} aria-hidden="true"/>Đăng nhập để sử dụng</span>
              : <ArrowRight size={20} className="card-arrow" aria-hidden="true"/>}
          </Link>;
        })}
      </div>
    </section>
  </>;
}
