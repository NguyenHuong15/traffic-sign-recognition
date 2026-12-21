import { useRef, useState } from "react";
import { ChevronDown, House, LogOut, Menu, UserCircle, UserRound } from "lucide-react";
import { Link, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

const pages = {
  signs: [null, "Danh mục biển báo"],
  image: ["Nhận diện", "Hình ảnh"],
  video: ["Nhận diện", "Video"],
  camera: ["Nhận diện", "Camera trực tiếp"],
  history: ["Cá nhân", "Lịch sử"],
  dashboard: ["Cá nhân", "Thống kê"],
  profile: ["Cá nhân", "Hồ sơ"],
  admin: ["Quản lý", "Bảng quản trị"],
  login: [null, "Đăng nhập"],
  register: [null, "Đăng ký"],
};

function Breadcrumbs() {
  const { pathname } = useLocation();
  const [, section, child] = pathname.split("/");
  const [group, name] = pages[section] ?? [null, "Trang chủ"];
  const signDetail = section === "signs" && child;

  return <nav className="breadcrumbs" aria-label="Vị trí hiện tại">
    <Link to="/" className="breadcrumbs-home" aria-label="Về trang chủ"><House size={23}/></Link>
    {group && <><span className="breadcrumbs-group">{group}</span><span className="breadcrumbs-separator" aria-hidden="true">/</span></>}
    {signDetail ? <><Link className="breadcrumbs-parent" to="/signs">{name}</Link>
      <span className="breadcrumbs-separator" aria-hidden="true">/</span>
      <span className="breadcrumbs-current" aria-current="page">Chi tiết biển báo</span></>
      : <span className="breadcrumbs-current" aria-current="page">{name}</span>}
  </nav>;
}

export default function Header({ expanded, menuButton, onMenu }) {
  const { user, signOut } = useAuth();
  const { state } = useLocation();
  const [accountOpen, setAccountOpen] = useState(false);
  const accountButton = useRef(null);
  const accountName = user?.role === "admin" ? "Quản trị viên" : user?.name;

  return <header className="topbar">
    <button type="button" ref={menuButton} aria-label="Mở menu" aria-expanded={expanded} aria-controls="primary-sidebar"
      className="mobile-menu btn ghost" onClick={onMenu}><Menu size={20}/></button>
    <Breadcrumbs/>
    <div className="account" onBlur={event => {
      if (!event.currentTarget.contains(event.relatedTarget)) setAccountOpen(false);
    }} onKeyDown={event => {
      if (event.key === "Escape" && accountOpen) {
        setAccountOpen(false);
        accountButton.current?.focus();
      }
    }}>
      {user ? <>
        <button type="button" ref={accountButton} className="account-trigger" aria-expanded={accountOpen}
          aria-controls="account-actions" aria-label={`Tài khoản ${accountName}`} onClick={() => setAccountOpen(value => !value)}>
          <span className="account-avatar" aria-hidden="true"><UserRound size={24} fill="currentColor"/></span>
          <span className="account-name">{accountName}</span><ChevronDown size={17} aria-hidden="true"/>
        </button>
        <div className="account-actions" id="account-actions" hidden={!accountOpen}>
          <Link to="/profile" onClick={() => setAccountOpen(false)}><UserCircle size={18}/>Hồ sơ</Link>
          <button type="button" onClick={() => { setAccountOpen(false); signOut(); }}><LogOut size={18}/>Đăng xuất</button>
        </div>
      </> : <Link to="/login" state={state} className="btn secondary"><UserCircle size={17}/>Đăng nhập</Link>}
    </div>
  </header>;
}
