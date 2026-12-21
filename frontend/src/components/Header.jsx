import { Menu, UserCircle } from "lucide-react";
import { Link } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";

export default function Header({ onMenu }) {
  const { user, signOut } = useAuth();
  return <header className="topbar"><button aria-label="Mở menu" className="mobile-menu btn ghost" onClick={onMenu}><Menu size={20}/></button>
    <span className="topbar-title">Hệ thống giao thông thông minh</span>
    <div className="account">{user ? <><Link to="/profile"><UserCircle size={18}/>{user.name}</Link><button className="btn ghost" onClick={signOut}>Đăng xuất</button></>
      : <Link to="/login" className="btn secondary"><UserCircle size={17}/>Đăng nhập</Link>}</div>
  </header>;
}
