"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { api, fmtDate, type Doc, type Gap } from "@/lib/api";
import { Icon } from "@/components/Icon";
import { ApiDown, Loading, PageHeader, Stat } from "@/components/ui";

type Dash = {
  stats: { documents: number; queries: number; unanswered: number };
  unanswered: Gap[];
  review_due: Doc[];
  recent: Doc[];
};

export default function Dashboard() {
  const [d, setD] = useState<Dash | null>(null);
  const [err, setErr] = useState("");
  useEffect(() => { api.get<Dash>("/dashboard").then(setD).catch((e) => setErr(e.message)); }, []);

  if (err) return <ApiDown message={err} />;
  if (!d) return <Loading />;

  const s = d.stats;
  if (s.documents === 0)
    return (
      <div className="card mx-auto mt-10 max-w-md p-8 text-center">
        <h1 className="text-lg font-semibold">Belum ada dokumen</h1>
        <p className="mt-1 text-sm text-muted">Tambahkan dokumen dulu, lalu tanyakan isinya lewat Chat.</p>
        <Link href="/capture" className="btn btn-primary mt-5"><Icon name="plus" /> Tambah dokumen</Link>
      </div>
    );

  const pct = s.queries ? Math.round(((s.queries - s.unanswered) / s.queries) * 100) : 0;
  const docs = d.review_due.length ? d.review_due : d.recent;

  return (
    <>
      <PageHeader title="Beranda" actions={<Link href="/chat" className="btn btn-primary"><Icon name="chat" /> Mulai bertanya</Link>} />

      <div className="grid gap-4 sm:grid-cols-3">
        <Stat label="Dokumen" value={s.documents} />
        <Stat label="Pertanyaan" value={s.queries} />
        <Stat label="Terjawab" value={`${pct}%`} />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <section className="card p-5">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-medium">Belum terjawab</h2>
            <Link href="/logs?tab=gaps" className="text-sm text-blue-600 hover:underline">Lihat semua</Link>
          </div>
          {d.unanswered.length === 0 ? <p className="py-4 text-sm text-muted">Semua pertanyaan terjawab.</p> : (
            <ul className="divide-y divide-[var(--border)]">
              {d.unanswered.map((g) => (
                <li key={g.key} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                  <span className="truncate">{g.question}</span>
                  <span className="shrink-0 text-xs text-muted">{g.count} kali</span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card p-5">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-medium">{d.review_due.length ? "Perlu ditinjau" : "Dokumen terbaru"}</h2>
            <Link href="/library" className="text-sm text-blue-600 hover:underline">Lihat semua</Link>
          </div>
          <ul className="divide-y divide-[var(--border)]">
            {docs.map((doc) => (
              <li key={doc.id} className="flex items-center justify-between gap-3 py-2.5 text-sm">
                <Link href={`/library?doc=${doc.id}`} className="truncate hover:text-blue-600">{doc.title}</Link>
                <span className="shrink-0 text-xs text-muted">{fmtDate(doc.last_checked)}</span>
              </li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}
