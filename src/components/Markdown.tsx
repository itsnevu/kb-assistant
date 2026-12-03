"use client";

import { Fragment, type ReactNode } from "react";

/** Renderer markdown kecil (tanpa HTML mentah → aman dari XSS): paragraf, **tebal**, *miring*, > kutipan, daftar, chip [S1]. */
export function Markdown({ text, onCite }: { text: string; onCite?: (label: string) => void }) {
  const blocks: ReactNode[] = [];
  // Emoji dari teks backend (mis. catatan peringatan) dibuang: UI hanya memakai ikon SVG.
  const lines = text.replace(/\r/g, "").replace(/\p{Extended_Pictographic}️?\s?/gu, "").split("\n");
  let i = 0;
  while (i < lines.length) {
    const line = lines[i];
    if (!line.trim()) { i++; continue; }
    if (line.startsWith(">")) {
      const buf: string[] = [];
      while (i < lines.length && lines[i].startsWith(">")) buf.push(lines[i++].replace(/^>\s?/, ""));
      blocks.push(<blockquote key={i}>{inline(buf.join(" "), onCite)}</blockquote>);
    } else if (/^\s*[-*]\s+/.test(line)) {
      const buf: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) buf.push(lines[i++].replace(/^\s*[-*]\s+/, ""));
      blocks.push(<ul key={i}>{buf.map((b, j) => <li key={j}>{inline(b, onCite)}</li>)}</ul>);
    } else if (/^\s*\d+[.)]\s+/.test(line)) {
      const buf: string[] = [];
      while (i < lines.length && /^\s*\d+[.)]\s+/.test(lines[i])) buf.push(lines[i++].replace(/^\s*\d+[.)]\s+/, ""));
      blocks.push(<ol key={i}>{buf.map((b, j) => <li key={j}>{inline(b, onCite)}</li>)}</ol>);
    } else {
      const buf: string[] = [];
      while (i < lines.length && lines[i].trim() && !/^(>|\s*[-*]\s+|\s*\d+[.)]\s+)/.test(lines[i])) buf.push(lines[i++].replace(/^#+\s*/, ""));
      blocks.push(<p key={i}>{buf.map((b, j) => <Fragment key={j}>{j > 0 && <br />}{inline(b, onCite)}</Fragment>)}</p>);
    }
  }
  return <div className="md">{blocks}</div>;
}

function inline(s: string, onCite?: (label: string) => void): ReactNode[] {
  const out: ReactNode[] = [];
  const re = /(\*\*[^*]+\*\*|\*[^*\s][^*]*\*|\[S\d+\](?:\s*,?\s*\[S\d+\])*|`[^`]+`)/g;
  let last = 0;
  let m: RegExpExecArray | null;
  let k = 0;
  while ((m = re.exec(s))) {
    if (m.index > last) out.push(s.slice(last, m.index));
    const t = m[0];
    if (t.startsWith("**")) out.push(<strong key={k++}>{inline(t.slice(2, -2), onCite)}</strong>);
    else if (t.startsWith("`")) out.push(<code key={k++} className="rounded bg-blue-50 px-1 text-[13px]">{t.slice(1, -1)}</code>);
    else if (t.startsWith("[S")) {
      for (const lab of t.match(/S\d+/g) ?? [])
        out.push(<button key={k++} type="button" className="cite" onClick={() => onCite?.(lab)}>{lab}</button>);
    } else out.push(<em key={k++}>{t.slice(1, -1)}</em>);
    last = m.index + t.length;
  }
  if (last < s.length) out.push(s.slice(last));
  return out;
}

/** Sorot kata-kata kueri di dalam potongan teks. */
export function Highlight({ text, query }: { text: string; query: string }) {
  const words = Array.from(new Set(query.toLowerCase().match(/[\p{L}\p{N}]{4,}/gu) ?? []));
  if (!words.length) return <>{text}</>;
  const re = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|")})`, "gi");
  return <>{text.split(re).map((p, i) => (i % 2 ? <mark key={i}>{p}</mark> : <Fragment key={i}>{p}</Fragment>))}</>;
}
