const images = import.meta.glob("../../assets/signs/*.{webp,png,jpeg}", {
  eager: true,
  import: "default",
  query: "?url",
});
const artwork = new Map(Object.entries(images).map(([path, url]) => [
  path.slice(path.lastIndexOf("/") + 1, path.lastIndexOf(".")), url,
]));

export default function SignArtwork({ sign, detail = false }) {
  const source = sign.image_url || artwork.get(sign.yolo_name);
  return (
    <div className={detail ? "sign-artwork sign-artwork-detail" : "sign-artwork"}>
      {source ? (
        <img
          src={source}
          alt={detail ? `Biển ${sign.code} – ${sign.name}` : ""}
          loading={detail ? "eager" : "lazy"}
          decoding="async"
        />
      ) : (
        <span>Chưa có hình minh họa</span>
      )}
    </div>
  );
}
