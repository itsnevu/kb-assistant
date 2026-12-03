"use client";

import { Icon } from "@/components/Icon";
import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { api, BASE, type Citation, type Message, type Session } from "@/lib/api";
import { Highlight, Markdown } from "@/components/Markdown";
import { ApiDown, toast } from "@/components/ui";

type Pending = { question: string; text: string; meta?: { label: string; level: string; confidence: number } };

export default function ChatPage() {
  const [sessions, setSessions] = useState<Session[]>([]);
  const [sid, setSid] = useState<string | null>(null);
  const [msgs, setMsgs] = useState<Message[]>([]);
  const [pending, setPending] = useState<Pending | null>(null);
  const [input, setInput] = useState("");
  const [source, setSource] = useState<{ cit: Citation; question: string } | null>(null);
  const [opts, setOpts] = useState<{ categories: string[]; tags: string[] }>({ categories: [], tags: [] });
  const [filters, setFilters] = useState<{ categories: string[]; tags: string[] }>({ categories: [], tags: [] });
  const [showFilters, setShowFilters] = useState(false);
  const [err, setErr] = useState("");
  const bottom = useRef<HTMLDivElement>(null);

  const loadSessions = useCallback(async () => {
    const s = await api.get<Session[]>("/sessions");
    setSessions(s);
    return s;
  }, []);

  useEffect(() => {
    (async () => {
      try {
        const s = await loadSessions();
        const saved = localStorage.getItem("kb_session");
        const pick = s.find((x) => x.id === saved)?.id ?? s[0]?.id ?? (await api.post<Session>("/sessions")).id;
        if (!s.length) await loadSessions();
        setSid(pick);
        const f = await api.get<{ doc_categories: string[]; tags: string[] }>("/filters");
        setOpts({ categories: f.doc_categories, tags: f.tags });
      } catch (e) {
        setErr((e as Error).message);
      }
    })();
  }, [loadSessions]);

  useEffect(() => {
    if (!sid) return;
    localStorage.setItem("kb_session", sid);
    api.get<Message[]>(`/sessions/${sid}/messages`).then(setMsgs);
  }, [sid]);

  function selectSession(id: string) {
    setSid(id);
    setSource(null);
  }

  useEffect(() => { bottom.current?.scrollIntoView({ behavior: "smooth" }); }, [msgs.length, pending?.text]);

  async function ask(question: string, regenerateId?: string) {
    if (!sid || !question.trim() || pending) return;
    setInput("");
    if (!regenerateId) setMsgs((m) => [...m, { id: "tmp", session_id: sid, role: "user", content: question } as Message]);
    else setMsgs((m) => m.filter((x) => x.id !== regenerateId));
    setPending({ question, text: "" });
    try {
      const f = { categories: filters.categories, tags: filters.tags };
      const r = await fetch(`${BASE}/chat`, {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ session_id: sid, question, filters: f, regenerate_id: regenerateId }),
      });
      if (!r.ok || !r.body) throw new Error((await r.json().catch(() => ({}))).detail ?? `HTTP ${r.status}`);
      const reader = r.body.getReader();
      const dec = new TextDecoder();
      let buf = "";
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop() ?? "";
        for (const line of lines) {
          if (!line.trim()) continue;
          const ev = JSON.parse(line);
          if (ev.type === "meta") setPending((p) => p && { ...p, meta: ev });
          else if (ev.type === "token") setPending((p) => p && { ...p, text: p.text + ev.t });
          else if (ev.type === "done") {
            setMsgs(await api.get<Message[]>(`/sessions/${sid}/messages`));
          }
        }
      }
      loadSessions();
    } catch (e) {
      toast((e as Error).message, "err");
    } finally {
      setPending(null);
    }
  }

  async function newSession() {
    const s = await api.post<Session>("/sessions");
    await loadSessions();
    selectSession(s.id);
  }

  async function removeSession(id: string) {
    if (!confirm("Hapus sesi ini beserta seluruh pesannya?")) return;
    await api.del(`/sessions/${id}`);
    const s = await loadSessions();
    selectSession(s[0]?.id ?? (await api.post<Session>("/sessions")).id);
    if (!s.length) loadSessions();
  }

  async function feedback(m: Message, rating: number) {
    await api.post(`/messages/${m.id}/feedback`, { rating });
    setMsgs((all) => all.map((x) => (x.id === m.id ? { ...x, feedback: rating > 0 ? 1 : 0 } : x)));
    toast("Terima kasih atas feedback-nya");
  }

  async function saveFaq(m: Message, question: string) {
    try {
      const d = await api.post<{ title: string }>(`/messages/${m.id}/faq`, { question });
      toast(`Disimpan sebagai FAQ: ${d.title}`);
    } catch (e) {
      toast((e as Error).message, "err");
    }
  }

  if (err) return <ApiDown message={err} />;
  const session = sessions.find((s) => s.id === sid);
  const nFilters = filters.categories.length + filters.tags.length;
  const lastAssistant = [...msgs].reverse().find((m) => m.role === "assistant");

  return (
    <div className="flex h-[calc(100vh-6rem)] gap-5 md:h-[calc(100vh-4rem)]">
      {/* daftar sesi */}
      <aside className="card hidden w-60 shrink-0 flex-col p-3 lg:flex">
        <button className="btn btn-primary mb-3 w-full" onClick={newSession}><Icon name="plus" /> Sesi baru</button>
        <div className="flex-1 overflow-y-auto">
          {sessions.map((s) => (
            <div key={s.id} className={`group mb-0.5 flex items-center rounded-lg ${s.id === sid ? "bg-blue-100 text-blue-600" : "text-muted hover:bg-blue-50"}`}>
              <button onClick={() => selectSession(s.id)} className="min-w-0 flex-1 truncate px-3 py-2 text-left text-sm">
                {s.pinned ? <Icon name="pin" size={12} className="mr-1 -mt-0.5" /> : null}{s.title}
              </button>
              <div className="hidden shrink-0 pr-1 group-hover:flex">
                <button title={s.pinned ? "Lepas pin" : "Pin"} className="rounded p-1 hover:text-blue-600" onClick={async () => { await api.patch(`/sessions/${s.id}`, { pinned: !s.pinned }); loadSessions(); }}><Icon name="pin" size={14} /></button>
                <button title="Hapus" className="rounded p-1 hover:text-[var(--red)]" onClick={() => removeSession(s.id)}><Icon name="trash" size={14} /></button>
              </div>
            </div>
          ))}
        </div>
      </aside>

      {/* percakapan */}
      <section className="flex min-w-0 flex-1 flex-col">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h1 className="truncate text-xl font-semibold">{session?.title ?? "Chat"}</h1>
          <div className="flex gap-2 lg:hidden">
            <button className="btn btn-sm" onClick={newSession}><Icon name="plus" /> Baru</button>
            {session && <button className="btn btn-sm btn-danger" onClick={() => removeSession(session.id)}><Icon name="trash" /></button>}
          </div>
        </div>

        {showFilters && (
          <div className="card mb-3 grid gap-4 p-4 sm:grid-cols-2">
            <ChipSelect label="Kategori" options={opts.categories} value={filters.categories} onChange={(v) => setFilters({ ...filters, categories: v })} />
            <ChipSelect label="Tag" options={opts.tags} value={filters.tags} onChange={(v) => setFilters({ ...filters, tags: v })} />
          </div>
        )}

        <div className="card flex-1 overflow-y-auto p-5">
          {msgs.length === 0 && !pending && <Welcome onAsk={ask} />}
          <div className="flex flex-col gap-5">
            {msgs.map((m, i) => {
              const q = msgs[i - 1]?.role === "user" ? msgs[i - 1].content : "";
              return m.role === "user" ? (
                <UserBubble key={m.id + i} text={m.content} />
              ) : (
                <AssistantBubble key={m.id} m={m} isLast={m.id === lastAssistant?.id} busy={!!pending}
                  onCite={(lab) => { const c = m.citations.find((x) => x.label === lab); if (c) setSource({ cit: c, question: q }); }}
                  onFollow={ask} onFeedback={(r) => feedback(m, r)} onRegenerate={() => ask(q, m.id)} onFaq={() => saveFaq(m, q)} />
              );
            })}
            {pending && (
              <div className="max-w-3xl">
                <div className="rounded-2xl rounded-tl-sm bg-surface-2 px-4 py-3">
                  {pending.text ? <div className="cursor-blink"><Markdown text={stripSources(pending.text)} /></div> :
                    <div className="flex flex-col gap-2"><div className="skeleton h-3 w-64" /><div className="skeleton h-3 w-48" /></div>}
                </div>
              </div>
            )}
          </div>
          <div ref={bottom} />
        </div>

        <form className="mt-3 flex gap-2" onSubmit={(e) => { e.preventDefault(); ask(input); }}>
          <button type="button" title="Filter kategori / tag" onClick={() => setShowFilters(!showFilters)}
            className={`btn px-3 ${showFilters || nFilters ? "!border-blue-300 !bg-blue-100 !text-blue-600" : ""}`}><Icon name="filter" />{nFilters ? nFilters : null}</button>
          <input className="input flex-1 !py-3" placeholder="Tanyakan sesuatu tentang dokumen internal…" value={input}
            onChange={(e) => setInput(e.target.value)} disabled={!!pending} maxLength={1000} />
          <button className="btn btn-primary px-6" disabled={!!pending || !input.trim()}>Kirim</button>
        </form>
      </section>

      {/* panel sumber */}
      {source && (
        <aside className="card fixed inset-x-3 bottom-3 top-16 z-30 flex flex-col overflow-hidden xl:static xl:w-96 xl:shrink-0">
          <div className="flex items-start justify-between gap-3 border-b border-line p-4">
            <div>
              <span className="cite">{source.cit.label}</span>
              <div className="mt-2 font-medium">{source.cit.title}</div>
              <div className="mt-1 text-xs text-muted">{source.cit.category} · skor {source.cit.score.toFixed(3)}</div>
            </div>
            <button className="btn btn-ghost btn-sm" onClick={() => setSource(null)} aria-label="Tutup"><Icon name="x" /></button>
          </div>
          <div className="flex-1 overflow-y-auto whitespace-pre-wrap p-4 text-sm leading-relaxed">
            <Highlight text={source.cit.snippet} query={source.question} />
          </div>
          <div className="border-t border-line p-3">
            <Link className="btn btn-sm w-full" href={`/library?doc=${source.cit.doc_id}`}>Buka dokumen lengkap <Icon name="arrowRight" size={14} /></Link>
          </div>
        </aside>
      )}
    </div>
  );
}

function Welcome({ onAsk }: { onAsk: (q: string) => void }) {
  const ex = ["Berapa hari cuti tahunan karyawan?", "Bagaimana prosedur pengadaan barang?", "Apa yang harus dilakukan saat insiden keamanan?"];
  return (
    <div className="mx-auto max-w-lg py-10 text-center">
      <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-100 text-blue-500"><Icon name="sparkle" size={26} /></div>
      <h2 className="text-lg font-semibold">Tanya apa saja tentang knowledge base</h2>
      <p className="mt-1 text-sm text-muted">Jawaban hanya diambil dari dokumen, lengkap dengan sitasi yang bisa diklik.</p>
      <div className="mt-5 flex flex-col gap-2">
        {ex.map((q) => <button key={q} className="btn justify-start" onClick={() => onAsk(q)}>{q}</button>)}
      </div>
    </div>
  );
}

function UserBubble({ text }: { text: string }) {
  return (
    <div className="flex justify-end">
      <div className="max-w-2xl rounded-2xl rounded-tr-sm bg-blue-400 px-4 py-2.5 text-white">{text}</div>
    </div>
  );
}

/** Baris "Sumber: …" di akhir jawaban dibuang dari tampilan: sumber sudah tampil sebagai chip dokumen. */
function stripSources(text: string) {
  return text.replace(/\n+\s*Sumber:[^\n]*\s*$/, "").trim();
}

function ActionBtn({ title, onClick, active, disabled, children }: { title: string; onClick: () => void; active?: string; disabled?: boolean; children: React.ReactNode }) {
  return (
    <button type="button" title={title} aria-label={title} disabled={disabled} onClick={onClick}
      className={`flex h-8 w-8 items-center justify-center rounded-lg text-muted transition-colors hover:bg-blue-50 hover:text-blue-600 disabled:opacity-40 ${active ?? ""}`}>
      {children}
    </button>
  );
}

function AssistantBubble({ m, isLast, busy, onCite, onFollow, onFeedback, onRegenerate, onFaq }: {
  m: Message; isLast: boolean; busy: boolean; onCite: (l: string) => void; onFollow: (q: string) => void;
  onFeedback: (r: number) => void; onRegenerate: () => void; onFaq: () => void;
}) {
  const mode = m.extra?.mode;
  const answered = mode === "llm" || mode === "extractive";
  const cited = m.citations.some((c) => c.cited) ? m.citations.filter((c) => c.cited) : m.citations.slice(0, 2);
  const docs = Array.from(new Map(cited.map((c) => [c.doc_id, c])).values());
  return (
    <div className="group max-w-3xl">
      <div className="rounded-2xl rounded-tl-sm bg-surface-2 px-4 py-3">
        <Markdown text={stripSources(m.content)} onCite={onCite} />
        {docs.length > 0 && (
          <div className="mt-1 flex flex-wrap gap-1.5">
            {docs.map((c) => (
              <button key={c.doc_id} className="inline-flex items-center gap-1 rounded-md px-1.5 py-0.5 text-xs text-blue-600 hover:bg-blue-100" onClick={() => onCite(c.label)}>
                <Icon name="file" size={12} /> {c.title}
              </button>
            ))}
          </div>
        )}
      </div>
      <div className="mt-1 flex items-center gap-0.5">
        <ActionBtn title="Membantu" onClick={() => onFeedback(1)} active={m.feedback === 1 ? "!bg-[var(--green-bg)] !text-[var(--green)]" : ""}><Icon name="thumbUp" /></ActionBtn>
        <ActionBtn title="Kurang membantu" onClick={() => onFeedback(-1)} active={m.feedback === 0 ? "!bg-[var(--red-bg)] !text-[var(--red)]" : ""}><Icon name="thumbDown" /></ActionBtn>
        <ActionBtn title="Salin" onClick={() => { navigator.clipboard.writeText(stripSources(m.content)); toast("Jawaban disalin"); }}><Icon name="copy" /></ActionBtn>
        {isLast && <ActionBtn title="Ulangi jawaban" disabled={busy} onClick={onRegenerate}><Icon name="refresh" /></ActionBtn>}
        {answered && <ActionBtn title="Simpan sebagai FAQ" onClick={onFaq}><Icon name="save" /></ActionBtn>}
      </div>
      {isLast && (m.extra?.followups?.length ?? 0) > 0 && (
        <div className="mt-2 flex flex-col items-start gap-1">
          {m.extra.followups!.map((f) => (
            <button key={f} className="inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-sm text-blue-600 hover:bg-blue-50" disabled={busy} onClick={() => onFollow(f)}>
              <Icon name="arrowRight" size={13} /> {f}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

function ChipSelect({ label, options, value, onChange }: { label: string; options: string[]; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <div>
      <div className="label">{label}</div>
      <div className="flex flex-wrap gap-1.5">
        {options.length === 0 && <span className="text-sm text-muted">-</span>}
        {options.map((o) => {
          const on = value.includes(o);
          return (
            <button key={o} type="button" onClick={() => onChange(on ? value.filter((x) => x !== o) : [...value, o])}
              className={`rounded-full border px-3 py-1 text-sm ${on ? "border-blue-300 bg-blue-100 text-blue-600" : "border-line text-muted hover:bg-blue-50"}`}>
              {o}
            </button>
          );
        })}
      </div>
    </div>
  );
}
