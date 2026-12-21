const artwork = import.meta.glob("../../assets/signs/*.webp", {
  eager: true,
  import: "default",
  query: "?url",
});

export default function SignArtwork({ sign, detail = false }) {
  const source = sign.image_url || artwork[`../../assets/signs/${sign.yolo_name}.webp`];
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
