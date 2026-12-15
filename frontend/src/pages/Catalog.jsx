import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Search } from "lucide-react";
import { useResource } from "../hooks/useResource";
import { EmptyState, ErrorMessage, Loading } from "../components/common/Feedback";
import SignArtwork from "../components/signs/SignArtwork";

export function Catalog() {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const { data: categories } = useResource("/categories");
  const { data, loading, error } = useResource(`/signs?${new URLSearchParams({ q, category })}`);
  return <><h1>Danh mục biển báo</h1><p className="lead">Tìm theo mã biển, tên hoặc nhóm biển báo.</p>
    <div className="filters panel"><label><Search size={17}/>Tìm biển báo<input value={q} onChange={event => setQ(event.target.value)} placeholder="Ví dụ P.102"/></label>
      <label>Danh mục<select value={category} onChange={event => setCategory(event.target.value)}><option value="">Tất cả</option>
        {categories?.map(row => <option key={row.id} value={row.slug}>{row.name}</option>)}</select></label></div>
    <ErrorMessage message={error}/>{loading ? <Loading/> : data?.length ? <div className="catalog-grid">
      {data.map(row => (
        <Link className="tool-card catalog-card" to={`/signs/${row.id}`} key={row.id}>
          <SignArtwork sign={row}/>
          <div className="catalog-card-copy">
            <span className="chip">{row.code}</span>
            <h3>{row.name}</h3>
            <p>{row.category.name}</p>
          </div>
        </Link>
      ))}
    </div> : !error && <EmptyState>Không tìm thấy biển báo.</EmptyState>}
    {data?.length > 0 && <p className="catalog-credit"><a className="text-link" href="/sign-image-credits.txt">Nguồn hình minh họa</a></p>}
  </>;
}

export function SignDetail() {
  const { id } = useParams();
  const { data, loading, error } = useResource(`/signs/${id}`);
  return <><Link to="/signs" className="text-link">← Danh mục biển báo</Link><ErrorMessage message={error}/>{loading && <Loading/>}
    {data && (
      <section className="panel sign-detail">
        <SignArtwork sign={data} detail/>
        <div>
          <p className="kicker">{data.code} · {data.category.name}</p>
          <h1>{data.name}</h1>
          <h2>Ý nghĩa</h2>
          <p>{data.meaning}</p>
        </div>
      </section>
    )}
  </>;
}
