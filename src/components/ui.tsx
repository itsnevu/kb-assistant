"use client";

import { Icon } from "@/components/Icon";
import { useCallback, useEffect, useState, type ReactNode } from "react";
import { api, getToken, setToken } from "@/lib/api";

export function PageHeader({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-center justify-between gap-3" data-subtitle={subtitle ? "" : undefined}>
      <h1 className="text-xl font-semibold tracking-tight text-ink">{title}</h1>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="card px-5 py-4">
      <div className="text-sm text-muted">{label}</div>
      <div className="mt-0.5 text-2xl font-semibold text-blue-600">{value}</div>
      {hint && <div className="text-xs text-muted">{hint}</div>}
    </div>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-blue-200 bg-blue-50/50 px-6 py-10 text-center">
      <div className="font-medium text-ink">{title}</div>
      {children && <div className="mt-2 text-sm text-muted">{children}</div>}
    </div>
  );
}

export function Alert({ kind = "info", children }: { kind?: "info" | "ok" | "warn" | "err"; children: ReactNode }) {
  const cls = {
    info: "bg-blue-50 border-blue-100 text-blue-600",
    ok: "bg-[var(--green-bg)] border-[#c6e9d6] text-[var(--green)]",
    warn: "bg-[var(--amber-bg)] border-[#f5e0b0] text-[var(--amber)]",
    err: "bg-[var(--red-bg)] border-[#f3c9c9] text-[var(--red)]",
  }[kind];
  return <div className={`rounded-xl border px-4 py-3 text-sm ${cls}`}>{children}</div>;
}

// ---------- toast sederhana
type Toast = { id: number; text: string; kind: "ok" | "err" };
let push: ((t: Omit<Toast, "id">) => void) | null = null;
export function toast(text: string, kind: "ok" | "err" = "ok") {
  push?.({ text, kind });
}
export function Toaster() {
  const [items, setItems] = useState<Toast[]>([]);
  useEffect(() => {
    push = (t) => {
      const id = Date.now() + Math.random();
      setItems((x) => [...x, { ...t, id }]);
      setTimeout(() => setItems((x) => x.filter((i) => i.id !== id)), 3500);
    };
    return () => {
      push = null;
    };
  }, []);
  return (
    <div className="fixed bottom-5 right-5 z-50 flex flex-col gap-2">
      {items.map((t) => (
        <div key={t.id} className={`card px-4 py-3 text-sm ${t.kind === "err" ? "text-[var(--red)]" : "text-ink"}`}>
          <Icon name={t.kind === "ok" ? "check" : "alert"} className="-mt-0.5 mr-2" />
          {t.text}
        </div>
      ))}
    </div>
  );
}

// ---------- admin
export function useAdmin() {
  const [admin, setAdmin] = useState(false);
  const check = useCallback(() => {
    const req = getToken()
      ? api.get<{ admin: boolean }>("/auth/check").then((r) => { if (!r.admin) setToken(null); return r.admin; })
      : Promise.resolve(false);
    req.then(setAdmin).catch(() => setAdmin(false));
  }, []);
  useEffect(() => {
    check();
    window.addEventListener("kb-auth", check);
    return () => window.removeEventListener("kb-auth", check);
  }, [check]);
  return admin;
}

export function AdminLogin({ note }: { note?: string }) {
  const [pw, setPw] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setErr("");
    try {
      const r = await api.post<{ token: string; message: string }>("/auth/login", { password: pw });
      setToken(r.token);
      toast(r.message);
    } catch (e) {
      setErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <form onSubmit={submit} className="card max-w-md p-5">
      <div className="flex items-center gap-2 font-medium"><Icon name="lock" className="text-blue-500" /> Area admin</div>
      <p className="mt-1 text-sm text-muted">{note ?? "Masukkan password admin untuk melanjutkan."}</p>
      <div className="mt-3 flex gap-2">
        <input type="password" className="input" placeholder="Password admin" value={pw} onChange={(e) => setPw(e.target.value)} />
        <button className="btn btn-primary" disabled={busy || !pw}>Masuk</button>
      </div>
      {err && <p className="mt-2 text-sm text-[var(--red)]">{err}</p>}
    </form>
  );
}

export function Modal({ open, onClose, title, children, wide }: { open: boolean; onClose: () => void; title: string; children: ReactNode; wide?: boolean }) {
  useEffect(() => {
    const f = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", f);
    return () => window.removeEventListener("keydown", f);
  }, [onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-start justify-center overflow-y-auto bg-[#243149]/20 p-4 pt-[6vh] backdrop-blur-[2px]" onClick={onClose}>
      <div className={`card w-full ${wide ? "max-w-4xl" : "max-w-xl"} p-6`} onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-start justify-between gap-4">
          <h2 className="text-lg font-semibold">{title}</h2>
          <button className="btn btn-ghost btn-sm" onClick={onClose} aria-label="Tutup"><Icon name="x" /></button>
        </div>
        {children}
      </div>
    </div>
  );
}

export function Tabs<T extends string>({ value, onChange, items }: { value: T; onChange: (v: T) => void; items: [T, React.ReactNode][] }) {
  return (
    <div className="tabs">
      {items.map(([k, label]) => (
        <button key={k} className="tab inline-flex items-center gap-1.5" data-active={value === k} onClick={() => onChange(k)}>{label}</button>
      ))}
    </div>
  );
}

export function Loading() {
  return (
    <div className="flex flex-col gap-4">
      <div className="skeleton h-8 w-60" />
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">{[0, 1, 2, 3].map((i) => <div key={i} className="skeleton h-28" />)}</div>
      <div className="skeleton h-64" />
    </div>
  );
}

export function ApiDown({ message }: { message: string }) {
  return (
    <div className="card max-w-xl p-6">
      <div className="font-medium">Tidak bisa terhubung ke API</div>
      <p className="mt-2 text-sm text-muted">Pastikan server Python berjalan: <code className="rounded bg-blue-50 px-1">cd kb-assistant && uvicorn api:app --port 8000</code></p>
      <p className="mt-2 text-xs text-[var(--red)]">{message}</p>
    </div>
  );
}
