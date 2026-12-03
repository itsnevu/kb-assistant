"use client";

import { Icon } from "@/components/Icon";
import Link from "next/link";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api, fmtDate, type Doc } from "@/lib/api";
import { AdminLogin, Alert, ApiDown, Empty, Modal, PageHeader, Tabs, toast, useAdmin } from "@/components/ui";

type Tab = "docs" | "review" | "trash";

export default function LibraryPage() {
  return <Suspense><Library /></Suspense>;
}

function Library() {
  const params = useSearchParams();
  const admin = useAdmin();
  const [tab, setTab] = useState<Tab>("docs");
  const [docs, setDocs] = useState<Doc[] | null>(null);
  const [trash, setTrash] = useState<Doc[]>([]);
  const [q, setQ] = useState("");
  const [cat, setCat] = useState("");
  const [cats, setCats] = useState<string[]>([]);
  const [sel, setSel] = useState<string[]>([]);
  const [open, setOpen] = useState<string | null>(params.get("doc"));
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const p = new URLSearchParams();
      if (q) p.set("q", q);
      if (cat) p.set("category", cat);
      const [d, t, f] = await Promise.all([
        api.get<Doc[]>(`/documents?${p}`), api.get<Doc[]>("/documents?deleted=true"), api.get<{ doc_categories: string[] }>("/filters"),
      ]);
      setDocs(d); setTrash(t); setCats(f.doc_categories);
    } catch (e) { setErr((e as Error).message); }
  }, [q, cat]);

  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);

  async function bulk(action: string, ids: string[], value = "") {
    try {
      const r = await api.post<{ count: number }>("/documents/bulk", { action, ids, value });
      toast(`${r.count} dokumen diproses`);
      setSel([]);
      load();
    } catch (e) { toast((e as Error).message, "err"); }
  }

  if (err) return <ApiDown message={err} />;
  const due = (docs ?? []).filter((d) => d.review_due);

  return (
    <>
      <PageHeader title="Dokumen" actions={<Link href="/capture" className="btn btn-primary"><Icon name="plus" /> Tambah</Link>} />
      <Tabs value={tab} onChange={setTab} items={[["docs", `Semua (${docs?.length ?? "…"})`], ["review", `Perlu ditinjau (${due.length})`], ["trash", `Trash (${trash.length})`]]} />

      <div className="mt-4">
        {tab === "docs" && (
          <>
            <div className="mb-4 flex flex-wrap gap-3">
              <input className="input max-w-sm" placeholder="Cari dokumen…" value={q} onChange={(e) => setQ(e.target.value)} />
              <select className="select max-w-56" value={cat} onChange={(e) => setCat(e.target.value)}>
                <option value="">Semua kategori</option>
                {cats.map((c) => <option key={c}>{c}</option>)}
              </select>
            </div>
            {admin && sel.length > 0 && (
              <div className="card mb-3 flex flex-wrap items-center gap-2 p-3 text-sm">
                <span className="mr-2 font-medium">{sel.length} dipilih</span>
                <button className="btn btn-sm" onClick={() => { const v = prompt("Kategori baru:"); if (v) bulk("category", sel, v); }}>Ubah kategori</button>
                <button className="btn btn-sm" onClick={() => { const v = prompt("Tag yang ditambahkan:"); if (v) bulk("tag", sel, v); }}>Tambah tag</button>
                <button className="btn btn-sm btn-danger" onClick={() => confirm(`Pindahkan ${sel.length} dokumen ke Trash?`) && bulk("delete", sel)}>Pindah ke Trash</button>
                <button className="btn btn-ghost btn-sm" onClick={() => setSel([])}>Batal</button>
              </div>
            )}
            {!docs ? <div className="skeleton h-64" /> : docs.length === 0 ? <Empty title="Tidak ada dokumen">Ubah pencarian atau tambahkan dokumen lewat Capture.</Empty> : (
              <div className="card divide-y divide-[var(--border)]">
                {docs.map((d) => (
                  <div key={d.id} className="flex items-center gap-3 px-4 py-3 hover:bg-[#fafcff]">
                    {admin && <input type="checkbox" className="accent-[var(--blue-400)]" checked={sel.includes(d.id)} onChange={(e) => setSel(e.target.checked ? [...sel, d.id] : sel.filter((x) => x !== d.id))} />}
                    <button className="min-w-0 flex-1 truncate text-left text-sm font-medium hover:text-blue-600" onClick={() => setOpen(d.id)}>{d.title}</button>
                    <span className="hidden shrink-0 text-xs text-muted sm:inline">{d.category}</span>
                    <span className="w-24 shrink-0 text-right text-xs text-muted">{fmtDate(d.updated_at)}</span>
                  </div>
                ))}
              </div>
            )}
          </>
        )}

        {tab === "review" && (
          <div className="card p-5">
            {due.length === 0 ? <Empty title="Semua dokumen masih segar" /> : (
              <>
                <button className="btn btn-sm mb-3" onClick={() => bulk("review", due.map((d) => d.id))}>Tandai semua sudah ditinjau</button>
                <table className="table">
                  <thead><tr><th>Dokumen</th><th>Pemilik</th><th>Terakhir dicek</th><th></th></tr></thead>
                  <tbody>{due.map((d) => (
                    <tr key={d.id}>
                      <td><button className="text-left hover:text-blue-600" onClick={() => setOpen(d.id)}>{d.title}</button></td>
                      <td>{d.owner || "-"}</td><td>{fmtDate(d.last_checked)}</td>
                      <td className="text-right"><button className="btn btn-sm" onClick={() => bulk("review", [d.id])}>Masih valid</button></td>
                    </tr>
                  ))}</tbody>
                </table>
              </>
            )}
          </div>
        )}

        {tab === "trash" && (
          !admin ? <AdminLogin note="Trash hanya bisa dikelola admin." /> : (
            <div className="card p-5">
              {trash.length === 0 ? <Empty title="Trash kosong" /> : (
                <>
                  <div className="mb-3 flex gap-2">
                    <button className="btn btn-sm" onClick={() => bulk("restore", trash.map((d) => d.id))}>Pulihkan semua</button>
                    <button className="btn btn-sm btn-danger" onClick={() => confirm("Hapus permanen semua dokumen di Trash? Tidak bisa dibatalkan.") && bulk("purge", trash.map((d) => d.id))}>Kosongkan Trash</button>
                  </div>
                  <table className="table">
                    <thead><tr><th>Dokumen</th><th>Kategori</th><th>Dihapus</th><th></th></tr></thead>
                    <tbody>{trash.map((d) => (
                      <tr key={d.id}>
                        <td>{d.title}</td><td>{d.category}</td><td>{fmtDate(d.deleted_at, true)}</td>
                        <td className="flex justify-end gap-2">
                          <button className="btn btn-sm" onClick={() => bulk("restore", [d.id])}>Pulihkan</button>
                          <button className="btn btn-sm btn-danger" onClick={() => confirm("Hapus permanen?") && bulk("purge", [d.id])}>Hapus permanen</button>
                        </td>
                      </tr>
                    ))}</tbody>
                  </table>
                </>
              )}
            </div>
          )
        )}

      </div>

      {open && <DocModal id={open} admin={admin} onClose={() => { setOpen(null); window.history.replaceState(null, "", "/library"); }} onChanged={load} />}
    </>
  );
}

function DocModal({ id, admin, onClose, onChanged }: { id: string; admin: boolean; onClose: () => void; onChanged: () => void }) {
  const [d, setD] = useState<Doc | null>(null);
  const [tab, setTab] = useState<"view" | "edit" | "versions">("view");
  const [form, setForm] = useState({ title: "", category: "", tags: "", owner: "", source: "", content: "" });
  const [err, setErr] = useState("");
  const load = useCallback(() => api.get<Doc>(`/documents/${id}`).then((x) => {
    setD(x);
    setForm({ title: x.title, category: x.category, tags: x.tags.join(", "), owner: x.owner, source: x.source, content: x.content ?? "" });
  }).catch((e) => setErr(e.message)), [id]);
  useEffect(() => { load(); }, [load]);

  async function save() {
    try {
      await api.put(`/documents/${id}`, { fields: form });
      toast("Tersimpan sebagai versi baru · indeks diperbarui");
      await load(); onChanged(); setTab("view");
    } catch (e) { toast((e as Error).message, "err"); }
  }

  return (
    <Modal open onClose={onClose} title={d?.title ?? "Memuat…"} wide>
      {err ? <Alert kind="err">{err}</Alert> : !d ? <div className="skeleton h-64" /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-1.5 text-xs">
            <span className="badge">{d.category}</span>
            {d.tags.map((t) => <span key={t} className="badge badge-gray">#{t}</span>)}
            <span className="badge badge-gray">v{d.version}</span>
            {d.deleted_at && <span className="badge badge-red">Di Trash</span>}
          </div>
          <div className="mb-4 text-xs text-muted">Pemilik: {d.owner || "-"} · Sumber: {d.source || "-"} · Dibuat {fmtDate(d.created_at)} · Diperbarui {fmtDate(d.updated_at, true)}</div>
          <Tabs value={tab} onChange={setTab} items={[["view", "Isi"], ["edit", "Edit"], ["versions", `Riwayat versi (${d.versions?.length ?? 0})`]]} />
          <div className="mt-4">
            {tab === "view" && <div className="max-h-[55vh] overflow-y-auto whitespace-pre-wrap rounded-xl bg-surface-2 p-4 text-sm leading-relaxed">{d.content}</div>}
            {tab === "edit" && (!admin ? <AdminLogin note="Edit dokumen hanya untuk admin. Setiap edit menyimpan versi baru." /> : (
              <div className="grid gap-3">
                <div className="grid gap-3 sm:grid-cols-2">
                  {(["title", "category", "tags", "owner", "source"] as const).map((k) => (
                    <div key={k} className={k === "title" ? "sm:col-span-2" : ""}>
                      <label className="label">{{ title: "Judul", category: "Kategori", tags: "Tag (koma)", owner: "Pemilik", source: "Sumber" }[k]}</label>
                      <input className="input" value={form[k]} onChange={(e) => setForm({ ...form, [k]: e.target.value })} />
                    </div>
                  ))}
                </div>
                <div><label className="label">Isi</label><textarea className="textarea min-h-64" value={form.content} onChange={(e) => setForm({ ...form, content: e.target.value })} /></div>
                <div className="flex justify-between">
                  <button className="btn btn-primary" onClick={save}>Simpan versi baru</button>
                  {!d.deleted_at && <button className="btn btn-danger" onClick={async () => {
                    if (!confirm("Pindahkan dokumen ini ke Trash?")) return;
                    await api.post("/documents/bulk", { action: "delete", ids: [id] }); toast("Dipindah ke Trash"); onChanged(); onClose();
                  }}>Pindah ke Trash</button>}
                </div>
              </div>
            ))}
            {tab === "versions" && (
              <table className="table">
                <thead><tr><th>Versi</th><th>Judul</th><th>Disimpan</th><th></th></tr></thead>
                <tbody>{(d.versions ?? []).map((v) => (
                  <tr key={v.version}>
                    <td>v{v.version}{v.version === d.version && <span className="badge badge-green ml-2">aktif</span>}</td>
                    <td>{v.title}</td><td>{fmtDate(v.saved_at, true)}</td>
                    <td className="text-right">{admin && v.version !== d.version && !d.deleted_at && (
                      <button className="btn btn-sm" onClick={async () => { await api.post(`/documents/${id}/restore-version`, { version: v.version }); toast(`Versi ${v.version} dipulihkan`); load(); onChanged(); }}>Pulihkan</button>
                    )}</td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </div>
        </>
      )}
    </Modal>
  );
}

