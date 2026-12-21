import { useRef, useState } from "react";
import { Outlet } from "react-router-dom";
import Header from "../components/Header";
import Sidebar from "../components/Sidebar";
import Footer from "../components/Footer";

export default function MainLayout() {
  const [expanded, setExpanded] = useState(false);
  const menuButton = useRef(null);
  return <div className="shell" onKeyDown={event => {
    if (event.key === "Escape" && expanded) {
      setExpanded(false);
      menuButton.current?.focus();
    }
  }}><Sidebar expanded={expanded} onNavigate={() => setExpanded(false)}/>
    {expanded && <button type="button" className="nav-backdrop" tabIndex={-1} aria-label="Đóng menu" onClick={() => setExpanded(false)}/>}
    <div className="main"><Header expanded={expanded} menuButton={menuButton} onMenu={() => setExpanded(value => !value)}/>
      <main className="content"><Outlet /></main><Footer/></div>
  </div>;
}
