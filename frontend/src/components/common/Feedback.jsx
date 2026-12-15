import { AlertCircle, Inbox, LoaderCircle } from "lucide-react";

export function Loading({ children = "Đang xử lý…" }) {
  return <div className="feedback" role="status"><LoaderCircle className="spin" size={19}/>{children}</div>;
}

export function ErrorMessage({ message }) {
  return message && <div className="feedback error" role="alert"><AlertCircle size={19}/>{message}</div>;
}

export function EmptyState({ children = "Chưa có dữ liệu." }) {
  return <div className="feedback muted"><Inbox size={19}/>{children}</div>;
}

export function ConfirmDialog({ label, onConfirm }) {
  return <button className="btn ghost" onClick={() => window.confirm(label) && onConfirm()}>{label}</button>;
}
