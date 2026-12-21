import { useState } from "react";
import { KeyRound, LogIn, UserPlus, UserRound } from "lucide-react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../services/api";
import { ErrorMessage } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";

export function Account({ register = false }) {
  const { user, establish } = useAuth();
  const location = useLocation();
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  if (user) return <Navigate to={location.state?.from || "/"} replace/>;
  async function submit(event) {
    event.preventDefault();
    const { name, email, password } = Object.fromEntries(new FormData(event.currentTarget));
    setError(""); setPending(true);
    try {
      if (register) await api("/auth/register", { method: "POST", body: { name, email, password } });
      const data = await api("/auth/login", { method: "POST", body: { email, password } });
      establish(data.access_token, data.user);
    } catch (cause) { setError(cause.message); }
    finally { setPending(false); }
  }
  return <div className="auth-layout">
    <div className="auth-scene" aria-hidden="true"/>
    <div className="auth-panel">
      <PageHeading icon={register ? UserPlus : LogIn} title={register ? "Tạo tài khoản" : "Đăng nhập"}>Lưu lịch sử nhận diện và xem thống kê của bạn.</PageHeading>
      <form className="form" onSubmit={submit}>
        {register && <label>Họ và tên<input name="name" autoComplete="name" minLength={2} maxLength={100} required/></label>}
        <label>Email<input type="email" name="email" autoComplete="email" required/></label>
        <label>Mật khẩu<input type="password" name="password" minLength={register ? 8 : undefined} maxLength={128} autoComplete={register ? "new-password" : "current-password"} required/></label>
        <ErrorMessage message={error}/><button className="btn primary" disabled={pending}>{pending ? "Đang xử lý…" : register ? "Đăng ký" : "Đăng nhập"}</button>
        <Link className="text-link" to={register ? "/login" : "/register"} state={location.state}>{register ? "Đã có tài khoản" : "Tạo tài khoản mới"}</Link>
      </form>
    </div>
  </div>;
}

export function Profile({ changePassword = false }) {
  const { token, user, establish } = useAuth();
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [pending, setPending] = useState(false);
  async function submit(event) {
    event.preventDefault(); const form = event.currentTarget;
    const body = Object.fromEntries(new FormData(form));
    setMessage(""); setError(""); setPending(true);
    try {
      const data = await api(changePassword ? "/users/password" : "/users/me", { token, method: "PUT", body });
      establish(changePassword ? data.access_token : token, changePassword ? user : data);
      if (changePassword) form.reset();
      setMessage(changePassword ? "Đã đổi mật khẩu." : "Đã cập nhật hồ sơ.");
    } catch (cause) { setError(cause.message); }
    finally { setPending(false); }
  }
  return <div className="narrow">
    <PageHeading icon={changePassword ? KeyRound : UserRound} title={changePassword ? "Đổi mật khẩu" : "Hồ sơ cá nhân"}/>
    <form className="panel form" onSubmit={submit}>
    {changePassword ? <><label>Mật khẩu hiện tại<input type="password" name="current_password" autoComplete="current-password" required/></label>
      <label>Mật khẩu mới<input type="password" name="new_password" autoComplete="new-password" minLength={8} required/></label></>
      : <><label>Email<input value={user.email} readOnly/></label><label>Họ và tên<input name="name" defaultValue={user.name} minLength={2} maxLength={100} required/></label></>}
    <ErrorMessage message={error}/>{message && <p className="feedback success" role="status">{message}</p>}
    <button className="btn primary" disabled={pending}>Lưu thay đổi</button>
    <Link className="text-link" to={changePassword ? "/profile" : "/profile/password"}>{changePassword ? "Quay lại hồ sơ" : "Đổi mật khẩu"}</Link>
  </form></div>;
}
