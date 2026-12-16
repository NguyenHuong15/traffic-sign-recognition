import { useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../services/api";
import { useResource } from "../hooks/useResource";
import { ConfirmDialog, EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";

export function AdminLayout() {
  return <><nav className="tabs" aria-label="Quản trị"><NavLink to="/admin" end>Tổng quan</NavLink><NavLink to="/admin/users">Người dùng</NavLink>
    <NavLink to="/admin/signs">Biển báo</NavLink><NavLink to="/admin/categories">Danh mục</NavLink></nav><Outlet/></>;
}

function useAdmin(path) {
  const { token } = useAuth();
  const [revision, setRevision] = useState(0);
  const [actionError, setActionError] = useState("");
  const [saving, setSaving] = useState(false);
  const { data, loading, error } = useResource(path, token, revision);
  async function mutate(url, method, body) {
    if (saving) return false;
    setActionError(""); setSaving(true);
    try { await api(url, { token, method, body }); setRevision(value => value + 1); return true; }
    catch (cause) { setActionError(cause.message); return false; }
    finally { setSaving(false); }
  }
  return { token, data, loading, error: actionError || error, saving, revision, mutate };
}

export function ManageUsers() {
  const [q, setQ] = useState("");
  const { data, error, loading, saving, mutate } = useAdmin(`/admin/users?${new URLSearchParams({ q })}`);
  const { user } = useAuth();
  return <><h1>Quản lý người dùng</h1><ErrorMessage message={error}/><label className="search-label">Tìm theo tên hoặc email<input value={q} onChange={event => setQ(event.target.value)}/></label>
    {loading && <Loading/>}{data?.length ? <div className="panel table-scroll"><table><thead><tr><th>Tên</th><th>Email</th><th>Quyền</th><th>Trạng thái</th><th></th></tr></thead>
      <tbody>{data.map(row => <tr key={row.id}><td>{row.name}</td><td>{row.email}</td><td>{row.role === "admin" ? "Quản trị" : "Người dùng"}</td>
        <td>{row.active ? "Hoạt động" : "Đã khóa"}</td><td><button disabled={saving || row.id === user.id} className="btn secondary" onClick={() => mutate(`/admin/users/${row.id}/status`, "PATCH", { active: !row.active })}>{row.active ? "Khóa" : "Mở khóa"}</button></td></tr>)}</tbody></table></div>
      : data && <EmptyState/>}</>;
}

export function ManageCatalog({ categories = false }) {
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState(null);
  const endpoint = `/admin/${categories ? "categories" : "signs"}`;
  const { data, token, revision, error, loading, saving, mutate } = useAdmin(categories ? endpoint : `${endpoint}?${new URLSearchParams({ q })}`);
  const { data: options } = useResource("/admin/categories", token, revision);
  async function save(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    if (!categories) fields.category_id = Number(fields.category_id);
    const url = editing ? `${endpoint}/${editing.id}` : endpoint;
    if (await mutate(url, editing ? "PUT" : "POST", fields)) setEditing(null);
  }
  return <><h1>{categories ? "Quản lý danh mục" : "Quản lý biển báo"}</h1><ErrorMessage message={error}/>
    <div className="split-layout"><div>
    {!categories && <label className="search-label">Tìm theo mã hoặc tên<input value={q} onChange={event => setQ(event.target.value)}/></label>}
    {loading && <Loading/>}{data?.length ? <div className="panel table-scroll"><table><thead><tr><th>{categories ? "Danh mục" : "Biển báo"}</th><th>Thao tác</th></tr></thead>
      <tbody>{data.map(row => <tr key={row.id}><td><strong>{row.name}</strong><small>{categories ? row.slug : `${row.code} · ${row.active ? "Hiển thị" : "Đã ẩn"}`}</small></td>
        <td><button className="btn ghost" onClick={() => setEditing(row)}>Sửa</button>
        {categories ? <ConfirmDialog label="Xóa danh mục" onConfirm={() => mutate(`${endpoint}/${row.id}`, "DELETE")}/>
          : <button className="btn ghost" disabled={saving} onClick={() => mutate(`${endpoint}/${row.id}/status`, "PATCH", { active: !row.active })}>{row.active ? "Ẩn" : "Hiện"}</button>}</td></tr>)}</tbody></table></div>
      : data && <EmptyState/>}</div>
      <form className="panel form" key={editing?.id || `new-${revision}`} onSubmit={save}><h2>{editing ? "Chỉnh sửa" : "Thêm mới"}</h2>
        <label>Tên<input name="name" defaultValue={editing?.name} required maxLength={categories ? 120 : 160}/></label>
        {categories ? <label>Mã danh mục<input name="slug" defaultValue={editing?.slug} pattern="[a-z0-9-]+" maxLength={40} required/></label> : <>
          {!editing && <><label>Mã biển<input name="code" required maxLength={32}/></label><label>Mã tra cứu duy nhất<input name="yolo_name" required maxLength={48}/></label></>}
          <label>Ý nghĩa<textarea name="meaning" defaultValue={editing?.meaning} required maxLength={2000}/></label>
          <label>Danh mục<select name="category_id" defaultValue={editing?.category.id || ""} required><option value="" disabled>Chọn danh mục</option>
            {options?.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}</select></label></>}
        <div className="actions"><button className="btn primary" disabled={saving}>Lưu</button>{editing && <button type="button" className="btn ghost" onClick={() => setEditing(null)}>Hủy</button>}</div>
      </form>
    </div></>;
}
