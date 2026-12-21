export default function SignFields({ sign, categories, showLookup = false }) {
  return <>
    <label>Tên biển báo<input name="name" defaultValue={sign?.name} required maxLength={160}/></label>
    {!sign && <label>Mã biển<input name="code" required maxLength={32}/></label>}
    {!sign && showLookup && <label>Mã tra cứu duy nhất<input name="yolo_name" required maxLength={48}/></label>}
    <label>Ý nghĩa<textarea name="meaning" defaultValue={sign?.meaning} required maxLength={2000}/></label>
    <label>Danh mục<select name="category_id" defaultValue={sign?.category.id || ""} required>
      <option value="" disabled>Chọn danh mục</option>
      {categories?.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
    </select></label>
  </>;
}
