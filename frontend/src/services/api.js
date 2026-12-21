export async function api(path, { token, method = "GET", body, raw = false, signal } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body && !(body instanceof FormData)) headers["Content-Type"] = "application/json";
  const response = await fetch(`/api${path}`, {
    method, headers, signal, body: !body || body instanceof FormData ? body : JSON.stringify(body),
  });
  if (response.status === 204) return null;
  if (response.ok) return raw ? response.blob() : response.json();
  const payload = await response.json().catch(() => null);
  if (token && response.status === 401) window.dispatchEvent(new Event("traffic:session-expired"));
  throw new Error(payload?.error?.message || `Không thể hoàn thành yêu cầu (HTTP ${response.status}).`);
}

export function fileBody(file) {
  const body = new FormData();
  body.set("file", file);
  return body;
}

export function cameraUrl() {
  const url = new URL("/api/detect/camera", window.location.href);
  url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
  return url;
}
