import { useState } from "react";
import { ChartColumn, Layers, Tags, Users } from "lucide-react";
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../contexts/AuthContext";
import { api } from "../services/api";
import { newSignRequest } from "../services/signs";
import { useResource } from "../hooks/useResource";
import { ConfirmDialog, EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";
import SignFields from "../components/signs/SignFields";
import SignImageEditor from "../components/signs/SignImageEditor";
import SignImageInput from "../components/signs/SignImageInput";

export function AdminLayout() {
  return <><nav className="tabs" aria-label="Quản trị">
    <NavLink to="/admin" end><ChartColumn size={17} aria-hidden="true"/>Tổng quan</NavLink>
    <NavLink to="/admin/users"><Users size={17} aria-hidden="true"/>Người dùng</NavLink>
    <NavLink to="/admin/signs"><Tags size={17} aria-hidden="true"/>Biển báo</NavLink>
    <NavLink to="/admin/categories"><Layers size={17} aria-hidden="true"/>Danh mục</NavLink>
  </nav><Outlet/></>;
}

function useAdmin(path) {
  const { token } = useAuth();
  const [revision, setRevision] = useState(0);
  const [actionError, setActionError] = useState("");
  const [saving, setSaving] = useState(false);
  const { data, loading, error } = useResource(path, token, revision);
  const refresh = () => setRevision(value => value + 1);
  async function mutate(url, method, body) {
    if (saving) return false;
    setActionError(""); setSaving(true);
    try { await api(url, { token, method, body }); refresh(); return true; }
    catch (cause) { setActionError(cause.message); return false; }
    finally { setSaving(false); }
  }
  return { token, data, loading, error: actionError || error, saving, revision, mutate, refresh };
}

export function ManageUsers() {
  const [q, setQ] = useState("");
  const { data, error, loading, saving, mutate } = useAdmin(`/admin/users?${new URLSearchParams({ q })}`);
  const { user } = useAuth();
  return <><PageHeading icon={Users} title="Quản lý người dùng"/><ErrorMessage message={error}/><label className="search-label">Tìm theo tên hoặc email<input value={q} onChange={event => setQ(event.target.value)}/></label>
    {loading && <Loading/>}{data?.length ? <div className="panel table-scroll"><table><thead><tr><th>Tên</th><th>Email</th><th>Quyền</th><th>Trạng thái</th><th></th></tr></thead>
      <tbody>{data.map(row => <tr key={row.id}><td>{row.name}</td><td>{row.email}</td><td>{row.role === "admin" ? "Quản trị" : "Người dùng"}</td>
        <td><span className={`chip ${row.active ? "" : "chip-inactive"}`}>{row.active ? "Hoạt động" : "Đã khóa"}</span></td><td><button disabled={saving || row.id === user.id} className="btn secondary" onClick={() => mutate(`/admin/users/${row.id}/status`, "PATCH", { active: !row.active })}>{row.active ? "Khóa" : "Mở khóa"}</button></td></tr>)}</tbody></table></div>
      : data && <EmptyState/>}</>;
}

export function ManageCatalog({ categories = false }) {
  const [q, setQ] = useState("");
  const [editing, setEditing] = useState(null);
  const endpoint = `/admin/${categories ? "categories" : "signs"}`;
  const { data, token, revision, error, loading, saving, mutate, refresh } = useAdmin(categories ? endpoint : `${endpoint}?${new URLSearchParams({ q })}`);
  const { data: options } = useResource("/admin/categories", token, revision);
  async function save(event) {
    event.preventDefault();
    const { artwork, ...fields } = Object.fromEntries(new FormData(event.currentTarget));
    if (!categories) fields.category_id = Number(fields.category_id);
    const { path, body } = !categories && !editing ? newSignRequest(fields, artwork) : {
      path: editing ? `${endpoint}/${editing.id}` : endpoint, body: fields,
    };
    if (await mutate(path, editing ? "PUT" : "POST", body)) setEditing(null);
  }
  return <><PageHeading icon={categories ? Layers : Tags} title={categories ? "Quản lý danh mục" : "Quản lý biển báo"}/><ErrorMessage message={error}/>
    <div className="split-layout"><div>
    {!categories && <label className="search-label">Tìm theo mã hoặc tên<input value={q} onChange={event => setQ(event.target.value)}/></label>}
    {loading && <Loading/>}{data?.length ? <div className="panel table-scroll manage-list"><table><thead><tr><th>{categories ? "Danh mục" : "Biển báo"}</th><th>Thao tác</th></tr></thead>
      <tbody>{data.map(row => <tr key={row.id}><td><strong>{row.name}</strong><small>{categories ? row.slug : `${row.code} · ${row.active ? "Hiển thị" : "Đã ẩn"}`}</small></td>
        <td><button className="btn ghost" onClick={() => setEditing(row)}>Sửa</button>
        {categories ? <ConfirmDialog label="Xóa danh mục" onConfirm={() => mutate(`${endpoint}/${row.id}`, "DELETE")}/>
          : <button className="btn ghost" disabled={saving} onClick={() => mutate(`${endpoint}/${row.id}/status`, "PATCH", { active: !row.active })}>{row.active ? "Ẩn" : "Hiện"}</button>}</td></tr>)}</tbody></table></div>
      : data && <EmptyState/>}</div>
      <div><form className="panel form" key={editing?.id || `new-${revision}`} onSubmit={save}><h2>{editing ? "Chỉnh sửa" : "Thêm mới"}</h2>
        {categories ? <>
          <label>Tên<input name="name" defaultValue={editing?.name} required maxLength={120}/></label>
          <label>Mã danh mục<input name="slug" defaultValue={editing?.slug} pattern="[a-z0-9-]+" maxLength={40} required/></label>
        </> : <>
          <SignFields sign={editing} categories={options} showLookup/>
          {!editing && <SignImageInput disabled={saving}/>}
        </>}
        <div className="actions"><button className="btn primary" disabled={saving}>Lưu</button>{editing && <button type="button" className="btn ghost" onClick={() => setEditing(null)}>Hủy</button>}</div>
      </form>
      {!categories && editing && <div className="panel">
        <SignImageEditor key={editing.id} sign={editing} token={token} onSaved={updated => {
          setEditing(current => current?.id === updated.id ? updated : current);
          refresh();
        }}/>
      </div>}
      </div>
    </div></>;
}
