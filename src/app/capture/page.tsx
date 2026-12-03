"use client";

import { Icon } from "@/components/Icon";
import { Suspense, useEffect, useRef, useState } from "react";
import { useSearchParams } from "next/navigation";
import { api } from "@/lib/api";
import { Alert, PageHeader, Tabs, toast } from "@/components/ui";

type Meta = { title: string; category: string; tags: string; owner: string; source: string };
type Result = { name?: string; status: "ok" | "dup" | "err"; message: string };
const EMPTY: Meta = { title: "", category: "Umum", tags: "", owner: "", source: "" };
const EXT = ["pdf", "docx", "txt", "md", "csv", "json"];

export default function CapturePage() {
  return <Suspense><Capture /></Suspense>;
}

function Capture() {
  const params = useSearchParams();
  const [tab, setTab] = useState<"file" | "text" | "url">("file");
  const [meta, setMeta] = useState<Meta>(EMPTY);
  const [cats, setCats] = useState<string[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const [content, setContent] = useState("");
  const [url, setUrl] = useState("");
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState<Result[]>([]);
  const [gap, setGap] = useState<string | null>(params.get("gap"));
  const [drag, setDrag] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    api.get<{ categories: string[] }>("/filters").then((f) => setCats(f.categories)).catch(() => {});
  }, []);

  function addFiles(list: FileList | null) {
    if (!list) return;
    const ok = Array.from(list).filter((f) => EXT.includes(f.name.split(".").pop()?.toLowerCase() ?? ""));
    if (ok.length < list.length) toast(`Sebagian berkas dilewati (format didukung: ${EXT.join(", ")})`, "err");
    setFiles((cur) => [...cur, ...ok].slice(0, 30));
  }

  function done(rs: Result[]) {
    setResults(rs);
    const n = rs.filter((r) => r.status === "ok").length;
    if (n) {
      toast(`${n} dokumen ditambahkan · indeks diperbarui`);
      if (gap) { toast(`Celah "${gap.slice(0, 40)}" ditandai Selesai`); setGap(null); }
      setMeta(EMPTY);
    }
    return n;
  }

  async function submit() {
    setBusy(true);
    setResults([]);
    try {
      if (tab === "file") {
        const fd = new FormData();
        files.forEach((f) => fd.append("files", f));
        Object.entries(meta).forEach(([k, v]) => fd.append(k, v));
        if (gap) fd.append("gap", gap);
        const r = await api.form<{ results: Result[] }>("/documents/upload", fd);
        if (done(r.results)) setFiles([]);
      } else if (tab === "text") {
        const r = await api.post<Result>("/documents", { ...meta, content, gap });
        if (done([r])) setContent("");
      } else {
        const r = await api.post<Result>("/documents/url", { ...meta, url, gap });
        if (done([{ ...r, name: url }])) setUrl("");
      }
    } catch (e) {
      setResults([{ status: "err", message: (e as Error).message }]);
    } finally {
      setBusy(false);
    }
  }

  const can = tab === "file" ? files.length > 0 : tab === "text" ? content.trim().length > 0 : /^https?:\/\//.test(url.trim());
  const f = (k: keyof Meta) => ({ value: meta[k], onChange: (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => setMeta({ ...meta, [k]: e.target.value }) });

  return (
    <>
      <PageHeader title="Tambah dokumen" />
      {gap && (
        <div className="mb-4">
          <Alert>
            <Icon name="target" className="mr-1 -mt-0.5" /> Celah pengetahuan: <b>{gap}</b>. Dokumen yang Anda simpan berikutnya akan menutup celah ini.{" "}
            <button className="underline" onClick={() => setGap(null)}>Lupakan</button>
          </Alert>
        </div>
      )}
      <Tabs value={tab} onChange={(v) => { setTab(v); setResults([]); }} items={[["file", <><Icon name="file" /> Berkas</>], ["text", <><Icon name="text" /> Teks</>], ["url", <><Icon name="globe" /> URL</>]]} />

      <div className="card mt-4 p-6">
        {tab === "file" && (
          <>
            <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
              onDrop={(e) => { e.preventDefault(); setDrag(false); addFiles(e.dataTransfer.files); }}
              onClick={() => fileRef.current?.click()}
              className={`cursor-pointer rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-colors ${drag ? "border-blue-400 bg-blue-100" : "border-blue-200 bg-blue-50/60 hover:bg-blue-50"}`}>
              <div className="flex justify-center text-blue-400"><Icon name="upload" size={34} /></div>
              <div className="mt-2 font-medium">Seret berkas ke sini atau klik untuk memilih</div>
              <div className="mt-1 text-sm text-muted">PDF, Word, TXT, CSV · maks 5 MB</div>
              <input ref={fileRef} type="file" multiple hidden accept={EXT.map((e) => "." + e).join(",")} onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
            </div>
            {files.length > 0 && (
              <ul className="mt-4 flex flex-col gap-1.5">
                {files.map((file, i) => (
                  <li key={i} className="flex items-center justify-between rounded-lg bg-surface-2 px-3 py-2 text-sm">
                    <span className="flex min-w-0 items-center gap-2 truncate"><Icon name="file" className="text-blue-400" /> {file.name} <span className="text-muted">· {(file.size / 1024).toFixed(0)} KB</span></span>
                    <button className="text-muted hover:text-[var(--red)]" onClick={() => setFiles(files.filter((_, j) => j !== i))} aria-label="Hapus"><Icon name="x" /></button>
                  </li>
                ))}
              </ul>
            )}
          </>
        )}
        {tab === "text" && (
          <div>
                        <textarea className="textarea min-h-56" value={content} onChange={(e) => setContent(e.target.value)} maxLength={50000}
              placeholder="Tempel isi SOP, notulen, FAQ, atau catatan di sini…" />
                      </div>
        )}
        {tab === "url" && (
          <div>
                        <input className="input" value={url} onChange={(e) => setUrl(e.target.value)} placeholder="https://contoh.go.id/kebijakan" />
          </div>
        )}

        <details className="mt-5 rounded-xl border border-line px-4 py-3">
          <summary className="cursor-pointer text-sm text-muted">Detail dokumen (opsional)</summary>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Judul</label>
              <input className="input" {...f("title")} disabled={tab === "file" && files.length > 1}
                placeholder={tab === "file" ? (files.length > 1 ? "Otomatis dari nama berkas" : "Otomatis dari nama berkas") : tab === "url" ? "Otomatis dari judul halaman" : "Otomatis dari baris pertama"} />
            </div>
            <div>
              <label className="label">Kategori</label>
              <input className="input" list="cats" {...f("category")} placeholder="Pilih atau ketik kategori baru" />
              <datalist id="cats">{cats.map((c) => <option key={c} value={c} />)}</datalist>
            </div>
            <div>
              <label className="label">Tag (pisahkan koma)</label>
              <input className="input" {...f("tags")} placeholder="mis. sop, cuti" />
            </div>
            <div><label className="label">Pemilik</label><input className="input" {...f("owner")} placeholder="mis. Divisi HR" /></div>
          </div>
        </details>

        <div className="mt-6 flex items-center gap-3">
          <button className="btn btn-primary" disabled={!can || busy} onClick={submit}>
            {busy ? "Memproses…" : tab === "url" ? "Ambil & simpan" : "Simpan"}
          </button>
        </div>

        {results.length > 0 && (
          <div className="mt-5 flex flex-col gap-2">
            {results.map((r, i) => (
              <Alert key={i} kind={r.status === "ok" ? "ok" : r.status === "dup" ? "warn" : "err"}>
                {r.name && <b>{r.name}: </b>}{r.message}
              </Alert>
            ))}
          </div>
        )}
      </div>
    </>
  );
}
