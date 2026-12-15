import { useState } from "react";
import { Outlet } from "react-router-dom";
import Header from "../components/Header";
import Sidebar from "../components/Sidebar";
import Footer from "../components/Footer";

export default function MainLayout() {
  const [expanded, setExpanded] = useState(false);
  return <div className="shell"><Sidebar expanded={expanded} onNavigate={() => setExpanded(false)}/>
    <div className="main"><Header onMenu={() => setExpanded(!expanded)}/>
      <main className="content"><Outlet /></main><Footer/></div>
  </div>;
}
