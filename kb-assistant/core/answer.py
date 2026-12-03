"""Pipeline jawaban RAG: rewrite → retrieve → konteks (budget) → LLM streaming / fallback ekstraktif."""
from __future__ import annotations

import re
import time
from typing import Iterator

from core import config, index, providers, retrieve, store

NOT_FOUND = "Informasi ini belum ada di knowledge base."

SYSTEM_PROMPT = f"""Anda adalah asisten knowledge retrieval internal perusahaan.
Aturan WAJIB:
1. Jawab HANYA berdasarkan KONTEKS yang diberikan. Jangan memakai pengetahuan umum di luar konteks.
2. Setiap klaim/kalimat faktual diberi penanda sumber seperti [S1] atau [S2] sesuai label konteks.
3. Jika jawabannya tidak ada di konteks, tulis persis: "{NOT_FOUND}" lalu berhenti.
4. Jangan mengarang angka, tanggal, nama, atau prosedur yang tidak tertulis di konteks.
5. Gunakan bahasa Indonesia yang ringkas dan jelas; gunakan poin-poin bila ada beberapa langkah/angka.
6. Akhiri jawaban dengan satu baris: "Sumber: " diikuti daftar label yang dipakai beserta judul dokumennya, mis. "Sumber: [S1] Judul A; [S2] Judul B"."""

REF_WORDS = re.compile(r"\b(itu|tersebut|tadi|nya|dia|mereka|bagaimana dengan|kalau|lalu|terus|selain itu|yang lain)\b", re.I)


def rewrite_query(question: str, history: list[dict]) -> str:
    """Rewrite pertanyaan lanjutan memakai 3 giliran pengguna terakhir (tanpa LLM, deterministik)."""
    q = question.strip()
    prev = [m["content"] for m in history if m["role"] == "user"][-3:]
    if not prev:
        return q
    toks = index.tokenize(q)
    if len(toks) >= 4 and not REF_WORDS.search(q):
        return q
    keep = []
    for p in reversed(prev):  # giliran terbaru diutamakan
        for t in index.tokenize(p):
            if t not in toks and t not in keep:
                keep.append(t)
    return f"{q} {' '.join(keep[:10])}".strip()


def build_context(hits: list[retrieve.Hit], budget: int = config.CONTEXT_BUDGET) -> tuple[str, list[retrieve.Hit]]:
    """Susun konteks ≤ budget karakter; bila lebih, buang potongan dengan skor terendah."""
    kept = sorted(hits, key=lambda h: -h.score)
    def render(hs):
        return "\n\n".join(f"[{h.label}] {h.title} (kategori: {h.category})\n{h.text}" for h in sorted(hs, key=lambda h: h.label))
    while kept and len(render(kept)) > budget:
        kept.pop()  # skor terendah
    if not kept and hits:  # satu potongan pun lebih panjang dari budget -> potong teksnya
        h = max(hits, key=lambda h: h.score)
        h.text = h.text[: budget - 200]
        kept = [h]
    return render(kept), sorted(kept, key=lambda h: h.label)


def _topic(title: str) -> str:
    """'Kebijakan Cuti Karyawan 2025' → 'cuti karyawan'; 'SOP Pengadaan Barang dan Jasa' → 'pengadaan barang dan jasa'."""
    t = re.sub(r"^(kebijakan|sop|panduan|ketentuan|kode etik dan kebijakan|pedoman|aturan)\s+", "", title.strip(), flags=re.I)
    t = re.sub(r"\s+\d{4}$", "", t)
    return t.lower()


def _phrase_followup(head: str, title: str) -> str:
    """Kalimat tanya yang wajar dari judul bagian dokumen."""
    h = head.lower()
    topic = _topic(title)
    first = h.split()[0]
    if first in ("prosedur", "alur", "cara", "langkah", "tujuan", "proses") and not (
            set(index.tokenize(h)) & set(index.tokenize(topic))):
        short = " ".join(w for w in topic.split()[:2] if w != "dan")
        return f"Bagaimana {h} {short}?"              # "Bagaimana prosedur pengajuan cuti karyawan?"
    return f"Bagaimana {h}?" if first in ("ketentuan", "aturan", "kebijakan") else f"Bagaimana ketentuan {h}?"


def _key_sentences(text: str, question: str, max_chars: int = 420) -> str:
    """Ambil kalimat/baris paling relevan dengan pertanyaan (urutan asli dipertahankan)."""
    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+|\n+", text) if len(p.strip()) > 3]
    if not parts:
        return text[:max_chars]
    q = set(index.tokenize(retrieve.expand_query(question)))

    def score(i: int) -> float:
        t = parts[i]
        s = 2.0 * len(q & set(index.tokenize(t)))
        s += 1.5 if re.search(r"\d", t) else 0           # pertanyaan kantor umumnya menanyakan angka/batas/waktu
        s += 1.0 if len(t) >= 40 else -2.0                # judul bagian pendek kurang informatif
        s -= 1.5 if t[0].islower() else 0                 # potongan yang mulai di tengah kalimat (efek overlap chunk)
        return s

    scored = sorted(range(len(parts)), key=lambda i: (-score(i), i))
    keep, total = [], 0
    for i in scored:
        if total + len(parts[i]) > max_chars and keep:
            break
        keep.append(i)
        total += len(parts[i])
        if len(keep) >= 3:
            break
    out = " ".join(parts[i] for i in sorted(keep))
    return out if len(out) <= max_chars + 80 else out[:max_chars].rsplit(" ", 1)[0] + "…"


def suggest_followups(question: str, hits: list[retrieve.Hit], n: int = 3) -> list[str]:
    """3 pertanyaan lanjutan dari judul bagian dokumen sumber yang belum ditanyakan."""
    out: list[str] = []
    qtok = set(index.tokenize(question))
    seen_docs = []
    for h in hits:
        if h.doc_id not in seen_docs:
            seen_docs.append(h.doc_id)
    for doc_id in seen_docs[:3]:
        d = store.get_document(doc_id)
        if not d:
            continue
        for line in d["content"].split("\n"):
            m = re.match(r"^\s*(?:\d+\.|[a-z]\.)\s+([^\n:]{4,60})$", line.strip())
            if not m:
                continue
            head = re.sub(r"\s*\([^)]*\)", "", m.group(1)).strip().rstrip(".")  # buang keterangan dalam kurung
            if not head or set(index.tokenize(head)) <= qtok:
                continue
            cand = _phrase_followup(head, d["title"])
            if cand not in out:
                out.append(cand)
            if len(out) >= n:
                return out
    generic = ["Apa saja dokumen yang membahas topik ini?", "Siapa pemilik kebijakan ini?", "Kapan kebijakan ini berlaku?"]
    for g in generic:
        if len(out) >= n:
            break
        out.append(g)
    return out[:n]


def prepare(question: str, history: list[dict], cfg: dict, filters: dict | None = None) -> dict:
    t0 = time.perf_counter()
    rebuilt = index.ensure_fresh()
    rq = rewrite_query(question, history)
    res = retrieve.search(question, top_k=cfg["top_k"], threshold=cfg["threshold"], filters=filters)
    if rq != question:
        # Pertanyaan lanjutan: coba juga versi yang diperkaya riwayat, pakai yang keyakinannya lebih tinggi.
        # Ini mencegah pertanyaan baru yang mandiri "tercemar" kata dari giliran sebelumnya.
        alt = retrieve.search(rq, top_k=cfg["top_k"], threshold=cfg["threshold"], filters=filters, coverage_query=question)
        if alt["confidence"] > res["confidence"]:
            res = alt
        else:
            rq = question
    context, used = build_context(res["hits"]) if res["answerable"] else ("", [])
    return {
        "question": question, "rewritten": rq, "filters": filters or {}, "hits": res["hits"], "used": used,
        "context": context, "confidence": res["confidence"], "coverage": res.get("coverage", 0),
        "answerable": res["answerable"], "index_rebuilt": rebuilt, "t0": t0, "mode": None, "provider": None,
        "error": None, "text": "", "followups": suggest_followups(question, res["hits"]) if res["answerable"] else [],
    }


def extractive(prep: dict, note: str = "") -> str:
    ranked = sorted(prep["used"] or prep["hits"], key=lambda h: -h.score)[:2]
    # Kutipan kedua hanya bila cukup dekat relevansinya dengan yang pertama (hindari kutipan "nyasar").
    top = [h for i, h in enumerate(ranked) if i == 0 or h.score >= 0.6 * ranked[0].score]
    lines = []
    if note:
        lines.append(f"> ⚠️ {note}\n")
    lines.append("**Mode ekstraktif**: kutipan paling relevan dari knowledge base "
                 "(klik chip sitasi untuk membaca konteks lengkap):\n")
    for h in sorted(top, key=lambda h: h.label):
        snippet = _key_sentences(h.text, prep.get("rewritten") or prep.get("question", ""))
        lines.append(f"**[{h.label}] {h.title}** · skor {h.score:.3f}\n> {snippet}\n")
    lines.append("Sumber: " + "; ".join(f"[{h.label}] {h.title}" for h in sorted(top, key=lambda h: h.label)))
    return "\n".join(lines)


def not_found_text(prep: dict) -> str:
    near = prep["hits"][0] if prep["hits"] else None
    extra = f"\n\nDokumen terdekat: *{near.title}* (skor {prep['confidence']:.3f}, di bawah ambang)." if near else ""
    return (f"{NOT_FOUND}{extra}\n\n**Saran:** tambahkan dokumen yang membahas topik ini lewat halaman **Capture**, "
            "atau ubah kata kunci / longgarkan filter dan ambang keyakinan.")


def _messages(prep: dict, history: list[dict]) -> list[dict]:
    msgs = [{"role": "system", "content": SYSTEM_PROMPT}]
    for m in history[-6:]:  # 3 giliran terakhir
        content = m["content"]
        if m["role"] == "assistant":
            content = content.split("\nSumber:")[0][:800]
        msgs.append({"role": m["role"], "content": content})
    msgs.append({"role": "user", "content": f"KONTEKS:\n{prep['context']}\n\nPERTANYAAN: {prep['question']}"})
    return msgs


def stream_answer(prep: dict, history: list[dict], cfg: dict) -> Iterator[str]:
    """Generator potongan teks. Setelah habis, prep['text'], ['mode'], ['provider'], ['error'] terisi."""
    if not prep["answerable"]:
        prep["mode"] = "not_found"
        prep["text"] = not_found_text(prep)
        yield prep["text"]
        return
    p = providers.get(cfg["provider"])
    if not p.is_configured(cfg):
        prep["mode"] = "extractive"
        prep["provider"] = "ekstraktif"
        prep["text"] = extractive(prep)
        yield prep["text"]
        return
    buf = []
    try:
        for tok in p.complete(_messages(prep, history), cfg=cfg, model=cfg["model"], temperature=cfg["temperature"], stream=True):
            buf.append(tok)
            yield tok
        text = "".join(buf).strip()
        if "sumber:" not in text.lower() and NOT_FOUND.lower() not in text.lower():
            labels = sorted(set(re.findall(r"\[(S\d+)\]", text))) or [h.label for h in prep["used"][:2]]
            by = {h.label: h.title for h in prep["used"]}
            tail = "\n\nSumber: " + "; ".join(f"[{lab}] {by[lab]}" for lab in labels if lab in by)
            buf.append(tail)
            yield tail
        prep["mode"] = "llm"
        prep["provider"] = f"{p.key}:{cfg['model']}"
    except providers.ProviderError as e:
        prep["error"] = str(e)
        prep["provider"] = "ekstraktif"
        prep["mode"] = "extractive"
        fb = ("\n\n" if buf else "") + extractive(prep, note=f"{e} Ditampilkan hasil ekstraktif.")
        buf.append(fb)
        yield fb
    prep["text"] = "".join(buf).strip()
    if NOT_FOUND.lower() in prep["text"].lower() and prep["mode"] == "llm":
        prep["mode"] = "llm_not_found"


def is_answered(prep: dict) -> bool:
    return prep["mode"] in ("llm", "extractive")


def citations_for(prep: dict) -> list[dict]:
    text = prep["text"]
    used = prep["used"]
    cited = set(re.findall(r"\[(S\d+)\]", text))
    return [h.as_citation() | {"cited": h.label in cited} for h in used]


def finalize(prep: dict, session_id: str, history: list[dict]) -> dict:
    """Simpan pesan asisten + knowledge log. Mengembalikan pesan tersimpan."""
    latency = int((time.perf_counter() - prep["t0"]) * 1000)
    msg = store.add_message(
        session_id, "assistant", prep["text"], citations=citations_for(prep) if is_answered(prep) else [],
        confidence=prep["confidence"], latency_ms=latency, provider=prep["provider"] or "-",
        extra={"mode": prep["mode"], "followups": prep["followups"], "rewritten": prep["rewritten"],
               "error": prep["error"], "coverage": prep["coverage"]},
    )
    store.add_log({
        "session_id": session_id, "message_id": msg["id"], "question": prep["question"], "rewritten": prep["rewritten"],
        "n_hits": len(prep["hits"]), "confidence": prep["confidence"], "answered": is_answered(prep),
        "provider": prep["provider"] or "-", "mode": prep["mode"], "latency_ms": latency,
        "top_doc": prep["hits"][0].title if prep["hits"] else None, "filters": _jsonable(prep["filters"]),
    })
    return msg


def _jsonable(f: dict) -> dict:
    return {k: (str(v) if not isinstance(v, (list, str, int, float, type(None))) else v) for k, v in (f or {}).items()}


def ask(question: str, session_id: str, cfg: dict, filters: dict | None = None) -> dict:
    """Jalur non-UI (dipakai smoke test): tanya → jawab → simpan → log."""
    history = store.list_messages(session_id)
    store.add_message(session_id, "user", question)
    prep = prepare(question, history, cfg, filters)
    "".join(stream_answer(prep, history, cfg))  # habiskan generator; teks final ada di prep["text"]
    msg = finalize(prep, session_id, history)
    return {"prep": prep, "message": msg}


def faq_content(question: str, answer_text: str, citations: list[dict]) -> str:
    """Susun dokumen FAQ dari pasangan tanya-jawab yang sudah diverifikasi pengguna."""
    body = re.sub(r"^>\s*⚠️.*$", "", answer_text, flags=re.M)          # buang catatan error provider
    body = re.split(r"\n\s*Sumber:", body)[0].strip()                    # baris Sumber diganti daftar rujukan
    refs = list(dict.fromkeys(c["title"] for c in citations))
    lines = [f"Pertanyaan: {question.strip()}", "", "Jawaban:", body]
    if refs:
        lines += ["", "Dokumen rujukan: " + "; ".join(refs)]
    return "\n".join(lines).strip()


def save_as_faq(question: str, message: dict, owner: str = "") -> dict:
    """Simpan jawaban terverifikasi sebagai dokumen kategori FAQ (Knowledge Sharing → Capture)."""
    if (message.get("extra") or {}).get("mode") not in ("llm", "extractive"):
        raise store.StoreError("Hanya jawaban yang bersumber dari knowledge base yang bisa disimpan sebagai FAQ.")
    content = faq_content(question, message["content"], message.get("citations") or [])
    doc = store.add_document(title=f"FAQ: {question.strip().rstrip('?')[:150]}?", content=content, category="FAQ",
                             tags=["faq", "dari-chat"], owner=owner or "Kontributor chat",
                             source=f"Chat sesi {message['session_id']} · pesan {message['id']}")
    index.refresh()
    return doc
