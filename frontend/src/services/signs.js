import { fileBody } from "./api";

export function newSignRequest(sign, image) {
  if (!image?.name) return { path: "/admin/signs", body: sign };
  const body = fileBody(image);
  body.set("sign", JSON.stringify(sign));
  return { path: "/admin/signs/with-image", body };
}
