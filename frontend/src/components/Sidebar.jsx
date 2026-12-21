import { Camera, ChartColumn, Clock3, House, Image, Layers, ShieldCheck, SquarePlay, UserCircle, UserPlus } from "lucide-react";
import { Link, NavLink, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

export default function Sidebar({ expanded, onNavigate }) {
  const { user, loading } = useAuth();
  const { state } = useLocation();
  return <aside id="primary-sidebar" className={`sidebar ${expanded ? "expanded" : ""}`}>
    <Link to="/" className="brand" onClick={onNavigate}>
      <span className="brand-mark" aria-hidden="true"><span/></span><span>traffic<span className="brand-domain">.ai</span></span>
    </Link>
    <nav aria-label="Điều hướng chính">
      <div className="nav-group">
        <NavLink to="/" end onClick={onNavigate}><House aria-hidden="true"/>Trang chủ</NavLink>
        <NavLink to="/signs" onClick={onNavigate}><Layers aria-hidden="true"/>Danh mục biển báo</NavLink>
      </div>
      <div className="nav-group" role="group" aria-labelledby="nav-detection">
        <span className="nav-caption" id="nav-detection">Nhận diện</span>
        <NavLink to="/image" onClick={onNavigate}><Image aria-hidden="true"/>Hình ảnh</NavLink>
        {user && <>
          <NavLink to="/video" onClick={onNavigate}><SquarePlay aria-hidden="true"/>Video</NavLink>
          <NavLink to="/camera" onClick={onNavigate}><Camera aria-hidden="true"/>Camera trực tiếp</NavLink>
        </>}
      </div>
      {user && <div className="nav-group" role="group" aria-labelledby="nav-personal">
        <span className="nav-caption" id="nav-personal">Cá nhân</span>
        <NavLink to="/history" onClick={onNavigate}><Clock3 aria-hidden="true"/>Lịch sử</NavLink>
        <NavLink to="/dashboard" onClick={onNavigate}><ChartColumn aria-hidden="true"/>Thống kê cá nhân</NavLink>
        <NavLink to="/profile" onClick={onNavigate}><UserCircle aria-hidden="true"/>Hồ sơ</NavLink>
      </div>}
      {!user && !loading && <div className="nav-group">
        <NavLink to="/register" state={state} onClick={onNavigate}><UserPlus aria-hidden="true"/>Đăng ký tài khoản</NavLink>
      </div>}
      {user?.role === "admin" && <div className="nav-group" role="group" aria-label="Quản trị">
        <NavLink to="/admin" onClick={onNavigate}><ShieldCheck aria-hidden="true"/>Bảng quản trị</NavLink>
      </div>}
    </nav>
  </aside>;
}
