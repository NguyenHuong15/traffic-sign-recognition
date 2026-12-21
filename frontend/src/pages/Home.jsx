import { ArrowRight, BookOpen, Camera, ImagePlus, Video } from "lucide-react";
import { Link } from "react-router-dom";

const tools = [
  ["/image", "Hình ảnh", "Tải ảnh, xem khung và lưu kết quả.", ImagePlus],
  ["/video", "Video", "Xử lý các khung hình và tải video đã đánh dấu.", Video],
  ["/camera", "Camera trực tiếp", "Nhận diện từng khung và bật cảnh báo tiếng Việt.", Camera],
];

export default function Home() {
  return <>
    <section className="hero"><div className="hero-copy"><div className="kicker">TRAFFIC SIGN RECOGNITION</div>
      <h1>Nhận diện<br/>biển báo giao thông</h1>
      <p>Phát hiện và tra cứu biển báo Việt Nam từ ảnh, video và camera trực tiếp.</p>
      <div className="actions"><Link to="/image" className="btn primary">Nhận diện ảnh <ArrowRight size={17}/></Link>
        <Link to="/signs" className="btn hero-link"><BookOpen size={17}/> Tra cứu biển báo</Link></div>
    </div></section>
    <section className="section"><h2>Chọn nguồn nhận diện</h2><div className="tool-grid">
      {tools.map(([path, title, detail, Icon]) => <Link to={path} className="tool-card" key={path}>
        <span className="tool-icon"><Icon size={22}/></span><h3>{title}</h3><p>{detail}</p><ArrowRight size={18} className="card-arrow"/>
      </Link>)}
    </div></section>
  </>;
}
