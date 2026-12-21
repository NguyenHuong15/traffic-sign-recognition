import { Activity, BookOpen, Camera, ChartColumn, House, ImagePlus, List, Shield, TrafficCone, UserCircle, Video } from "lucide-react";
import { Link, NavLink } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

const groups = [
  ["Tổng quan", [["/", "Trang chủ", House], ["/signs", "Danh mục biển báo", BookOpen]]],
  ["Nhận diện", [["/image", "Hình ảnh", ImagePlus], ["/video", "Video", Video], ["/camera", "Camera trực tiếp", Camera]]],
  ["Không gian cá nhân", [["/history", "Lịch sử", List], ["/dashboard", "Thống kê", ChartColumn]]],
];

export default function Sidebar({ expanded, onNavigate }) {
  const { user } = useAuth();
  return <aside className={`sidebar ${expanded ? "expanded" : ""}`}>
    <Link to="/" className="brand" onClick={onNavigate}><span className="brand-mark"><TrafficCone size={22}/></span><span>Traffic AI<small>BIỂN BÁO VIỆT NAM</small></span></Link>
    <nav aria-label="Điều hướng chính">{groups.map(([name, links]) => <div className="nav-group" key={name}>
      <div className="nav-heading">{name}</div>
      {links.map(([path, label, Icon]) => <NavLink key={path} to={path} end={path === "/"} onClick={onNavigate}><Icon size={18}/>{label}</NavLink>)}
    </div>)}
    {user && <div className="nav-group"><NavLink to="/profile" onClick={onNavigate}><UserCircle size={18}/>Hồ sơ</NavLink></div>}
    {user?.role === "admin" && <div className="nav-group"><div className="nav-heading">Quản trị</div><NavLink to="/admin" onClick={onNavigate}><Shield size={18}/>Bảng quản trị</NavLink></div>}</nav>
    <div className="sidebar-foot"><Activity size={15}/> ITS · Traffic Sign Recognition</div>
  </aside>;
}
