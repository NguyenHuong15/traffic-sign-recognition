import { Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import MainLayout from "./layouts/MainLayout";
import Home from "./pages/Home";
import ImageDetection from "./pages/ImageDetection";
import VideoDetection from "./pages/VideoDetection";
import CameraDetection from "./pages/CameraDetection";
import { Account, Profile } from "./pages/Account";
import { Catalog, SignDetail } from "./pages/Catalog";
import { History, HistoryDetail } from "./pages/History";
import Dashboard from "./pages/Dashboard";
import { AdminLayout, ManageCatalog, ManageUsers } from "./pages/Admin";
import { useAuth } from "./contexts/AuthContext";
import { ErrorMessage, Loading } from "./components/common/Feedback";

function Protected({ admin = false }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <Loading/>;
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }}/>;
  return admin && user.role !== "admin" ? <ErrorMessage message="Bạn không có quyền quản trị."/> : <Outlet/>;
}

export default function App() {
  return <Routes><Route element={<MainLayout/>}>
    <Route index element={<Home/>}/>
    <Route path="image" element={<ImageDetection/>}/>
    <Route path="signs" element={<Catalog/>}/><Route path="signs/:id" element={<SignDetail/>}/>
    <Route path="login" element={<Account key="login"/>}/><Route path="register" element={<Account key="register" register/>}/>
    <Route element={<Protected/>}>
      <Route path="video" element={<VideoDetection/>}/><Route path="camera" element={<CameraDetection/>}/>
      <Route path="profile" element={<Profile key="profile"/>}/><Route path="profile/password" element={<Profile key="password" changePassword/>}/>
      <Route path="history" element={<History/>}/><Route path="history/:id" element={<HistoryDetail/>}/>
      <Route path="dashboard" element={<Dashboard/>}/>
    </Route>
    <Route element={<Protected admin/>}><Route path="admin" element={<AdminLayout/>}>
      <Route index element={<Dashboard admin/>}/><Route path="users" element={<ManageUsers/>}/>
      <Route path="signs" element={<ManageCatalog key="signs"/>}/><Route path="categories" element={<ManageCatalog key="categories" categories/>}/>
    </Route></Route>
    <Route path="*" element={<ErrorMessage message="Không tìm thấy trang."/>}/>
  </Route></Routes>;
}
