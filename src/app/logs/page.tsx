"use client";

import { Icon } from "@/components/Icon";
import Link from "next/link";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, fmtDate, type Gap } from "@/lib/api";
import { AdminLogin, ApiDown, Empty, Modal, PageHeader, Tabs, toast, useAdmin } from "@/components/ui";

type Log = { id: string; ts: string; question: string; answered: boolean; confidence: number | null; mode: string | null; provider: string | null; latency_ms: number | null; top_doc: string | null; feedback: number | null };

export default function LogsPage() {
  return <Suspense><Logs /></Suspense>;
}

function Logs() {
  const params = useSearchParams();
  const [tab, setTab] = useState<"log" | "gaps">(params.get("tab") === "gaps" ? "gaps" : "log");
  return (
    <>
      <PageHeader title="Log" />
      <Tabs value={tab} onChange={setTab} items={[["log", "Riwayat"], ["gaps", "Belum terjawab"]]} />
      <div className="mt-4">{tab === "log" ? <LogTable /> : <Gaps />}</div>
    </>
  );
}

function LogTable() {
  const admin = useAdmin();
  const [rows, setRows] = useState<Log[] | null>(null);
  const [text, setText] = useState("");
  const [status, setStatus] = useState("Semua");
  const [fb, setFb] = useState("Semua");
  const [err, setErr] = useState("");
  const [confirmClear, setConfirmClear] = useState(false);
  const qs = new URLSearchParams({ text, status, feedback: fb }).toString();
  const load = useCallback(() => api.get<Log[]>(`/logs?${qs}`).then(setRows).catch((e) => setErr(e.message)), [qs]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);

  if (err) return <ApiDown message={err} />;
  return (
    <>
      <div className="card p-4">
        <div className="mb-4 flex flex-wrap items-center gap-3">
          <input className="input max-w-xs" placeholder="Cari pertanyaan…" value={text} onChange={(e) => setText(e.target.value)} />
          <select className="select max-w-44" value={status} onChange={(e) => setStatus(e.target.value)}>
            {["Semua", "Terjawab", "Tak terjawab"].map((s) => <option key={s}>{s}</option>)}
          </select>
          <select className="select max-w-48" value={fb} onChange={(e) => setFb(e.target.value)}>
            {[["Semua", "Semua feedback"], ["Positif", "Feedback positif"], ["Negatif", "Feedback negatif"], ["Tanpa feedback", "Tanpa feedback"]].map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
          <div className="ml-auto flex gap-2">
            <button className="btn btn-sm" onClick={() => api.download(`/logs?${qs}&fmt=csv`, "knowledge_log.csv")}><Icon name="download" /> CSV</button>
            <button className="btn btn-sm" onClick={() => api.download(`/logs?${qs}&fmt=json`, "knowledge_log.json")}><Icon name="download" /> JSON</button>
            <button className="btn btn-sm btn-danger" onClick={() => setConfirmClear(true)}>Bersihkan log</button>
          </div>
        </div>
        {!rows ? <div className="skeleton h-64" /> : rows.length === 0 ? <Empty title="Belum ada log yang cocok" /> : (
          <div className="max-h-[60vh] overflow-auto rounded-xl border border-line">
            <table className="table">
              <thead><tr><th>Pertanyaan</th><th>Status</th><th>Feedback</th><th>Waktu</th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.id}>
                  <td className="min-w-64">{r.question}</td>
                  <td>{r.answered ? <span className="badge badge-green">Terjawab</span> : <span className="badge badge-red">Belum</span>}</td>
                  <td>{r.feedback == null ? null : r.feedback > 0 ? <Icon name="thumbUp" className="text-[var(--green)]" /> : <Icon name="thumbDown" className="text-[var(--red)]" />}</td>
                  <td className="whitespace-nowrap text-muted">{fmtDate(r.ts, true)}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        )}
      </div>
      <Modal open={confirmClear} onClose={() => setConfirmClear(false)} title="Bersihkan semua log?">
        {!admin ? <AdminLogin note="Membersihkan log hanya untuk admin." /> : (
          <>
            <p className="text-sm text-muted">Semua riwayat pencarian akan dihapus. Jejak audit JSONL tetap disimpan.</p>
            <div className="mt-4 flex gap-2">
              <button className="btn btn-danger" onClick={async () => { const r = await api.del<{ count: number }>("/logs"); toast(`${r.count} log dihapus`); setConfirmClear(false); load(); }}>Ya, bersihkan</button>
              <button className="btn" onClick={() => setConfirmClear(false)}>Batal</button>
            </div>
          </>
        )}
      </Modal>
    </>
  );
}

const STATUS_BADGE: Record<string, string> = { Terbuka: "badge-red", Ditugaskan: "badge-amber", Selesai: "badge-green", Diabaikan: "badge-gray" };

function Gaps() {
  const admin = useAdmin();
  const [data, setData] = useState<{ gaps: Gap[]; statuses: string[]; terms: [string, number][] } | null>(null);
  const [show, setShow] = useState("open");
  const [edit, setEdit] = useState<Gap | null>(null);
  const load = useCallback(() => api.get<typeof data>("/gaps").then(setData), []);
  useEffect(() => { load(); }, [load]);
  if (!data) return <div className="skeleton h-64" />;
  const list = data.gaps.filter((g) => show === "all" || !["Selesai", "Diabaikan"].includes(g.status));
  return (
    <div>
      <div className="card p-4">
        <div className="mb-3 flex flex-wrap items-center gap-2">
          <select className="select max-w-48" value={show} onChange={(e) => setShow(e.target.value)}>
            <option value="open">Yang masih terbuka</option><option value="all">Semua</option>
          </select>
        </div>
        {list.length === 0 ? <Empty title="Tidak ada celah">Semua pertanyaan sudah terjawab oleh knowledge base.</Empty> : (
          <ul className="flex flex-col gap-2">
            {list.map((g) => (
              <li key={g.key} className="rounded-xl border border-line p-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="font-medium">{g.question}</div>
                  <span className={`badge ${STATUS_BADGE[g.status]}`}>{g.status}</span>
                </div>
                <div className="mt-1 text-xs text-muted">Ditanyakan {g.count} kali · {fmtDate(g.last)}{g.owner && ` · PIC: ${g.owner}`}</div>
                {g.note && <div className="mt-1 text-xs text-muted">Catatan: {g.note}</div>}
                <div className="mt-2 flex gap-2">
                  <Link className="btn btn-sm btn-primary" href={`/capture?gap=${encodeURIComponent(g.question)}`}><Icon name="plus" /> Tambah jawaban</Link>
                  <button className="btn btn-sm" onClick={() => setEdit(g)}>Ubah status</button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
      {edit && (
        <Modal open onClose={() => setEdit(null)} title="Kelola celah pengetahuan">
          {!admin ? <AdminLogin note="Menugaskan celah hanya untuk admin." /> : <GapForm g={edit} statuses={data.statuses} onSaved={() => { setEdit(null); load(); }} />}
        </Modal>
      )}
    </div>
  );
}

function GapForm({ g, statuses, onSaved }: { g: Gap; statuses: string[]; onSaved: () => void }) {
  const [f, setF] = useState({ status: g.status, owner: g.owner, note: g.note });
  return (
    <div className="grid gap-3">
      <p className="text-sm">{g.question}</p>
      <div><label className="label">Status</label>
        <select className="select" value={f.status} onChange={(e) => setF({ ...f, status: e.target.value })}>{statuses.map((s) => <option key={s}>{s}</option>)}</select></div>
      <div><label className="label">PIC</label><input className="input" value={f.owner} onChange={(e) => setF({ ...f, owner: e.target.value })} placeholder="mis. Divisi HR" /></div>
      <div><label className="label">Catatan</label><input className="input" value={f.note} onChange={(e) => setF({ ...f, note: e.target.value })} /></div>
      <button className="btn btn-primary w-fit" onClick={async () => { await api.put("/gaps", { key: g.key, question: g.question, ...f }); toast("Celah diperbarui"); onSaved(); }}>Simpan</button>
    </div>
  );
}
