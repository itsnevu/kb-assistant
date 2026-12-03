// Klien API, semua request lewat rewrite /api/kb/* → FastAPI (kb-assistant/api.py).
export const BASE = "/api/kb";
const TOKEN_KEY = "kb_admin_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}
export function setToken(t: string | null) {
  if (t) localStorage.setItem(TOKEN_KEY, t);
  else localStorage.removeItem(TOKEN_KEY);
  window.dispatchEvent(new Event("kb-auth"));
}

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

function headers(json = true): HeadersInit {
  const h: Record<string, string> = {};
  if (json) h["Content-Type"] = "application/json";
  const t = getToken();
  if (t) h["x-admin-token"] = t;
  return h;
}

async function handle<T>(r: Response): Promise<T> {
  if (!r.ok) {
    let msg = `HTTP ${r.status}`;
    try {
      const j = await r.json();
      msg = typeof j.detail === "string" ? j.detail : JSON.stringify(j.detail ?? j);
    } catch {}
    if (r.status === 401 && msg.includes("login admin")) setToken(null);
    throw new ApiError(msg, r.status);
  }
  return r.json() as Promise<T>;
}

export const api = {
  get: <T>(path: string) => fetch(BASE + path, { headers: headers(false), cache: "no-store" }).then(handle<T>),
  post: <T>(path: string, body?: unknown) =>
    fetch(BASE + path, { method: "POST", headers: headers(), body: JSON.stringify(body ?? {}) }).then(handle<T>),
  put: <T>(path: string, body?: unknown) =>
    fetch(BASE + path, { method: "PUT", headers: headers(), body: JSON.stringify(body ?? {}) }).then(handle<T>),
  patch: <T>(path: string, body?: unknown) =>
    fetch(BASE + path, { method: "PATCH", headers: headers(), body: JSON.stringify(body ?? {}) }).then(handle<T>),
  del: <T>(path: string) => fetch(BASE + path, { method: "DELETE", headers: headers(false) }).then(handle<T>),
  form: <T>(path: string, fd: FormData) => fetch(BASE + path, { method: "POST", headers: headers(false), body: fd }).then(handle<T>),
  /** Unduh berkas (endpoint admin butuh header, jadi tidak bisa pakai <a href>). */
  download: async (path: string, filename: string) => {
    const r = await fetch(BASE + path, { headers: headers(false) });
    if (!r.ok) return handle(r);
    const url = URL.createObjectURL(await r.blob());
    const a = Object.assign(document.createElement("a"), { href: url, download: filename });
    a.click();
    URL.revokeObjectURL(url);
  },
};

// ---------- tipe data
export type Doc = {
  id: string; title: string; category: string; tags: string[]; owner: string; source: string; version: number;
  created_at: string; updated_at: string; deleted_at: string | null; reviewed_at: string | null; chars: number;
  last_checked: string; review_due?: boolean; content?: string;
  versions?: { version: number; title: string; saved_at: string }[];
};
export type Citation = { label: string; doc_id: string; chunk_id: string; title: string; category: string; score: number; snippet: string; cited?: boolean };
export type Message = {
  id: string; session_id: string; role: "user" | "assistant"; content: string; citations: Citation[];
  confidence: number | null; latency_ms: number | null; provider: string | null; created_at: string;
  extra: { mode?: string; followups?: string[]; error?: string | null }; feedback: number | null;
};
export type Session = { id: string; title: string; created_at: string; pinned: number };
export type Gap = { key: string; question: string; count: number; last: string; best_conf: number; status: string; owner: string; note: string };

export function fmtDate(s?: string | null, time = false) {
  if (!s) return "-";
  const d = new Date(s);
  return d.toLocaleString("id-ID", time ? { dateStyle: "medium", timeStyle: "short" } : { dateStyle: "medium" });
}
