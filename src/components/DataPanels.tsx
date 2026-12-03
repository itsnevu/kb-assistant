"use client";

import { useEffect, useRef, useState } from "react";
import { api, fmtDate } from "@/lib/api";
import { Icon } from "@/components/Icon";
import { Alert, toast } from "@/components/ui";

type IndexStats = { built: boolean; stale: boolean; chunks: number; documents: number; vocab: number; built_at: string | null; avg_tokens: number; size_kb?: number };

export function IndexPanel() {
  const [s, setS] = useState<IndexStats | null>(null);
  const [busy, setBusy] = useState(false);
  const load = () => api.get<IndexStats>("/index").then(setS);
  useEffect(() => { load(); }, []);
  async function run(force: boolean) {
    setBusy(true);
    const r = await api.post<{ rechunked: number; chunks: number; seconds: number }>("/index/refresh", { force });
    toast(`Indeks diperbarui: ${r.rechunked} dokumen di-chunk, ${r.chunks} chunk, ${r.seconds} dtk`);
    setBusy(false); load();
  }
  if (!s) return <div className="skeleton h-40" />;
  return (
    <div className="card p-5">
      {s.stale && <div className="mb-4"><Alert kind="warn">Indeks belum sinkron dengan dokumen terbaru.</Alert></div>}
      <div className="grid grid-cols-2 gap-4 text-sm sm:grid-cols-4">
        {[["Dokumen", s.documents], ["Chunk", s.chunks], ["Kosakata", s.vocab], ["Rata-rata token/chunk", s.avg_tokens]].map(([k, v]) => (
          <div key={k as string} className="rounded-xl bg-surface-2 p-4"><div className="text-muted">{k}</div><div className="mt-1 text-xl font-semibold text-blue-600">{v}</div></div>
        ))}
      </div>
      <p className="mt-4 text-xs text-muted">Dibangun {fmtDate(s.built_at, true)} · {s.size_kb ?? 0} KB · chunk 700 karakter, overlap 140 · hybrid TF-IDF + BM25</p>
      <div className="mt-4 flex gap-2">
        <button className="btn btn-primary" disabled={busy} onClick={() => run(false)}>Perbarui (inkremental)</button>
        <button className="btn" disabled={busy} onClick={() => run(true)}>Bangun ulang penuh</button>
      </div>
    </div>
  );
}

export function BackupPanel({ onDone }: { onDone: () => void }) {
  const ref = useRef<HTMLInputElement>(null);
  async function imp(file: File) {
    const fd = new FormData();
    fd.append("file", file);
    try {
      const r = await api.form<Record<string, number>>("/backup/import", fd);
      toast(`Impor selesai: ${Object.entries(r).map(([k, v]) => `${v} ${k}`).join(", ")}`);
      onDone();
    } catch (e) { toast((e as Error).message, "err"); }
  }
  return (
    <div className="card grid gap-6 p-5 sm:grid-cols-2">
      <div>
        <div className="font-medium">Ekspor backup</div>
        <p className="mt-1 text-sm text-muted">Semua dokumen, versi, sesi, pesan, log, dan celah dalam satu berkas JSON.</p>
        <button className="btn btn-primary mt-3" onClick={() => api.download("/backup", `kb-backup-${new Date().toISOString().slice(0, 10)}.json`)}><Icon name="download" /> Unduh backup JSON</button>
      </div>
      <div>
        <div className="font-medium">Impor backup</div>
        <p className="mt-1 text-sm text-muted">Data dari backup digabung; dokumen duplikat dilewati.</p>
        <button className="btn mt-3" onClick={() => ref.current?.click()}><Icon name="upload" /> Pilih berkas backup</button>
        <input ref={ref} type="file" accept=".json" hidden onChange={(e) => { const f = e.target.files?.[0]; if (f) imp(f); e.target.value = ""; }} />
      </div>
    </div>
  );
}
