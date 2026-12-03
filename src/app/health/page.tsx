"use client";

import { Icon } from "@/components/Icon";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { ApiDown, PageHeader, Stat } from "@/components/ui";

type Check = { name: string; ok: boolean | null; detail: string };
type Eval = {
  threshold: number;
  run: { n_in: number; n_out: number; hit1: number; hit3: number; mrr: number; recall_threshold: number; reject_rate: number; accuracy: number; seconds: number;
    rows: { Pertanyaan: string; "Dokumen benar": string; Peringkat: number | string; Keyakinan: number; "Lolos ambang": string }[] };
  sweep: Record<string, string | number>[];
};
const pct = (x: number) => `${Math.round(x * 1000) / 10}%`;

export default function HealthPage() {
  const [checks, setChecks] = useState<Check[] | null>(null);
  const [ev, setEv] = useState<Eval | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { api.get<{ checks: Check[] }>("/health").then((r) => setChecks(r.checks)).catch((e) => setErr(e.message)); }, []);

  if (err) return <ApiDown message={err} />;
  return (
    <>
      <PageHeader title="Health" subtitle="Status sistem dan evaluasi kualitas pencarian." />
      <section className="card p-5">
        <h2 className="mb-3 font-medium">Pemeriksaan sistem</h2>
        {!checks ? <div className="skeleton h-40" /> : (
          <table className="table">
            <tbody>{checks.map((c) => (
              <tr key={c.name}>
                <td className="w-10">{c.ok === true ? <span className="badge badge-green">OK</span> : c.ok === false ? <span className="badge badge-red">Gagal</span> : <span className="badge badge-amber">Info</span>}</td>
                <td className="font-medium">{c.name}</td>
                <td className="text-muted">{c.detail}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </section>

      <section className="card mt-5 p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-medium">Evaluasi retrieval</h2>
            <p className="text-sm text-muted">Mengukur apakah dokumen yang benar muncul di peringkat atas, dan apakah pertanyaan di luar topik ditolak.</p>
          </div>
          <button className="btn btn-primary" disabled={busy} onClick={async () => { setBusy(true); setEv(await api.get<Eval>("/health/evaluate")); setBusy(false); }}>
            {busy ? "Menjalankan…" : <><Icon name="play" size={14} /> Jalankan evaluasi</>}
          </button>
        </div>
        {ev && (
          <>
            <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
              <Stat label="Hit@1" value={pct(ev.run.hit1)} hint={`${ev.run.n_in} pertanyaan dalam topik`} />
              <Stat label="Hit@3" value={pct(ev.run.hit3)} />
              <Stat label="MRR" value={ev.run.mrr.toFixed(2)} />
              <Stat label="Akurasi ambang" value={pct(ev.run.accuracy)} hint={`${pct(ev.run.reject_rate)} luar topik ditolak · ambang ${ev.threshold}`} />
            </div>
            <div className="mt-5 grid gap-5 lg:grid-cols-2">
              <div className="max-h-96 overflow-auto rounded-xl border border-line">
                <table className="table">
                  <thead><tr><th>Pertanyaan</th><th>Peringkat</th><th>Skor</th></tr></thead>
                  <tbody>{ev.run.rows.map((r) => (
                    <tr key={r.Pertanyaan}><td>{r.Pertanyaan}<div className="text-xs text-muted">{r["Dokumen benar"]}</div></td>
                      <td>{r.Peringkat === 1 ? <span className="badge badge-green">1</span> : <span className="badge badge-amber">{r.Peringkat}</span>}</td>
                      <td>{r.Keyakinan}</td></tr>
                  ))}</tbody>
                </table>
              </div>
              <div className="max-h-96 overflow-auto rounded-xl border border-line">
                <table className="table">
                  <thead><tr>{Object.keys(ev.sweep[0] ?? {}).map((k) => <th key={k}>{k}</th>)}</tr></thead>
                  <tbody>{ev.sweep.map((r, i) => <tr key={i}>{Object.values(r).map((v, j) => <td key={j}>{String(v)}</td>)}</tr>)}</tbody>
                </table>
              </div>
            </div>
            <p className="mt-3 text-xs text-muted">Selesai dalam {ev.run.seconds} detik.</p>
          </>
        )}
      </section>
    </>
  );
}
