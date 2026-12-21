import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { ChevronDown, ChevronRight, Layers, Plus, Search } from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useResource } from "../hooks/useResource";
import { api } from "../services/api";
import { newSignRequest } from "../services/signs";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import PageHeading from "../components/common/PageHeading";
import SignArtwork from "../components/signs/SignArtwork";
import SignFields from "../components/signs/SignFields";
import SignImageEditor from "../components/signs/SignImageEditor";
import SignImageInput from "../components/signs/SignImageInput";

const categoryTabs = [
  ["", "Tất cả"], ["cam", "Biển cấm"], ["canh-bao", "Cảnh báo"],
  ["hieu-lenh", "Hiệu lệnh"], ["chi-dan", "Chỉ dẫn"],
];

const featuredSigns = new Map([
  "P.102", "I.407a", "I.434a", "P.106a", "P.123a", "P.123b", "P.124a",
  "P.127-40", "P.127-50", "P.127-60", "P.127-80", "P.130",
].map((code, index) => [code, index]));

const signOrder = sign => featuredSigns.get(sign.yolo_name) ?? featuredSigns.size;

function AddSignForm({ categories, token, onCancel }) {
  const navigate = useNavigate();
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function save(event) {
    event.preventDefault();
    if (saving) return;
    const { name, code, meaning, category_id, artwork } = Object.fromEntries(new FormData(event.currentTarget));
    const { path, body } = newSignRequest({ name, code, yolo_name: code, meaning, category_id: Number(category_id) }, artwork);
    setSaving(true);
    setError("");
    try {
      const sign = await api(path, { token, method: "POST", body });
      navigate(`/signs/${sign.id}`);
    } catch (cause) {
      setError(cause.message);
    } finally {
      setSaving(false);
    }
  }

  return <form className="panel form" id="add-sign" onSubmit={save}>
    <h2>Thêm biển báo</h2>
    <ErrorMessage message={error}/>
    <SignFields categories={categories}/>
    <SignImageInput disabled={saving}/>
    <div className="actions">
      <button className="btn primary" disabled={saving}>{saving ? "Đang lưu…" : "Lưu biển báo"}</button>
      <button type="button" className="btn ghost" disabled={saving} onClick={onCancel}>Hủy</button>
    </div>
  </form>;
}

export function Catalog() {
  const { user, token } = useAuth();
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [adding, setAdding] = useState(false);
  const { data: categories, error: categoryError } = useResource("/categories");
  const query = q.trim();
  const { data, loading, error } = useResource(`/signs?${new URLSearchParams({ q: query, category })}`);
  const canAdd = user?.role === "admin";
  const otherCategories = (categories ?? []).filter(row => !categoryTabs.some(([slug]) => slug === row.slug));
  const otherCategory = otherCategories.some(row => row.slug === category) ? category : "";
  const signs = data && !query && !category ? [...data].sort((a, b) => signOrder(a) - signOrder(b)) : data;

  return <section className="catalog" aria-labelledby="catalog-title">
    <PageHeading id="catalog-title" icon={Layers} title="Danh mục biển báo" action={canAdd && (
      <button type="button" className="btn primary" aria-expanded={adding} aria-controls="add-sign"
        disabled={adding || !categories?.length} onClick={() => setAdding(true)}><Plus size={20}/>Thêm biển báo</button>
    )}>Tra cứu biển báo giao thông Việt Nam theo mã, tên hoặc nhóm biển.</PageHeading>
    {canAdd && adding && <AddSignForm categories={categories} token={token} onCancel={() => setAdding(false)}/>}
    <div className="catalog-toolbar">
      <div className="catalog-categories" role="group" aria-label="Lọc theo loại biển">
        {categoryTabs.map(([slug, name]) => (
          <button type="button" key={slug} className="catalog-filter" aria-pressed={category === slug}
            onClick={() => setCategory(slug)}>{name}</button>
        ))}
        {otherCategories.length > 0 && <div className="catalog-other">
          <select aria-label="Danh mục khác" value={otherCategory} onChange={event => setCategory(event.target.value)}
            className="catalog-filter" data-selected={Boolean(otherCategory)}>
            <option value="" disabled>Khác</option>
            {otherCategories.map(row => <option key={row.id} value={row.slug}>{row.name}</option>)}
          </select>
          <ChevronDown size={15} aria-hidden="true"/>
        </div>}
      </div>
      <label className="catalog-search">
        <Search size={23} aria-hidden="true"/>
        <input type="search" aria-label="Tìm theo mã hoặc tên biển báo" value={q} maxLength={100}
          onChange={event => setQ(event.target.value)} placeholder="Tìm theo mã hoặc tên biển báo…"/>
      </label>
    </div>
    <ErrorMessage message={error || categoryError}/>{loading ? <Loading/> : signs?.length ? <div className="catalog-grid">
      {signs.map(row => (
        <Link className="catalog-card" to={`/signs/${row.id}`} key={row.id}>
          <SignArtwork sign={row}/>
          <div className="catalog-card-detail">
            <div className="catalog-card-copy">
              <span className="catalog-code">{row.code}</span>
              <h2>{row.name}</h2>
              <p>{row.category.name}</p>
            </div>
            <ChevronRight size={20} aria-hidden="true"/>
          </div>
        </Link>
      ))}
    </div> : !error && <EmptyState>Không tìm thấy biển báo.</EmptyState>}
  </section>;
}

export function SignDetail() {
  const { id } = useParams();
  const { user, token } = useAuth();
  const [revision, setRevision] = useState(0);
  const { data, loading, error } = useResource(`/signs/${id}`, undefined, revision);
  return <><Link to="/signs" className="back-link">← Danh mục biển báo</Link><ErrorMessage message={error}/>{loading && <Loading/>}
    {data && (
      <section className="panel sign-detail">
        <SignArtwork sign={data} detail/>
        <div>
          <div className="actions sign-detail-meta"><span className="chip code">{data.code}</span><span className="muted">{data.category.name}</span></div>
          <h1>{data.name}</h1>
          <h2>Ý nghĩa</h2>
          <p>{data.meaning}</p>
          {user?.role === "admin" && <div className="sign-image-editor">
            <SignImageEditor key={data.id} sign={data} token={token} onSaved={() => setRevision(value => value + 1)}/>
          </div>}
        </div>
      </section>
    )}
  </>;
}
