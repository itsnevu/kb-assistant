"""Retrieval hybrid: TF-IDF (word + char n-gram) + BM25, cosine, filter, MMR, ambang keyakinan."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from sklearn.metrics.pairwise import cosine_similarity

from core import index

# Ekspansi sinonim kecil (domain kantor, Indonesia)
SYNONYMS = {
    "cuti": ["libur", "izin"], "izin": ["cuti"], "gaji": ["upah", "remunerasi", "payroll"],
    "upah": ["gaji"], "karyawan": ["pegawai", "staf"], "pegawai": ["karyawan"], "staf": ["karyawan"],
    "pengadaan": ["pembelian", "procurement"], "pembelian": ["pengadaan"], "vendor": ["pemasok", "supplier"],
    "pemasok": ["vendor"], "supplier": ["vendor"], "kata sandi": ["password"], "password": ["sandi"],
    "sandi": ["password"], "risiko": ["risk"], "keamanan": ["security"], "data pribadi": ["pdp", "privasi"],
    "biaya": ["anggaran", "ongkos"], "anggaran": ["biaya"], "lembur": ["overtime"], "wfh": ["remote", "kerja jarak jauh"],
    "remote": ["wfh"], "laptop": ["perangkat", "komputer"], "perjalanan dinas": ["dinas", "travel"],
    "reimburse": ["klaim", "penggantian"], "klaim": ["reimburse", "penggantian"], "insiden": ["kejadian", "pelanggaran"],
    "onboarding": ["orientasi", "karyawan baru"], "persetujuan": ["approval"], "approval": ["persetujuan"],
}

W_WORD, W_CHAR, W_BM25 = 0.45, 0.20, 0.35
BM25_K = 6.0  # normalisasi BM25 -> s/(s+k), stabil lintas kueri (bukan relatif ke maksimum)


@dataclass
class Hit:
    chunk_id: str
    doc_id: str
    title: str
    category: str
    tags: list
    text: str
    score: float
    parts: dict = field(default_factory=dict)
    chunk_index: int = 0
    start: int = 0
    end: int = 0
    label: str = ""

    def as_citation(self) -> dict:
        return {"label": self.label, "doc_id": self.doc_id, "chunk_id": self.chunk_id, "title": self.title,
                "category": self.category, "score": round(self.score, 4), "snippet": self.text,
                "start": self.start, "end": self.end}


def expand_query(q: str) -> str:
    low = q.lower()
    extra = []
    for k, syns in SYNONYMS.items():
        if k in low:
            extra += [s for s in syns if s not in low]
    return q + (" " + " ".join(dict.fromkeys(extra)) if extra else "")


def _passes(c: dict, filters: dict | None) -> bool:
    if not filters:
        return True
    cats = filters.get("categories")
    if cats and c["category"] not in cats:
        return False
    tags = filters.get("tags")
    if tags and not set(tags) & set(c["tags"]):
        return False
    d_from, d_to = filters.get("date_from"), filters.get("date_to")
    day = (c.get("updated_at") or "")[:10]
    if d_from and day < str(d_from):
        return False
    if d_to and day > str(d_to):
        return False
    return True


def search(query: str, top_k: int = 5, threshold: float = 0.0, filters: dict | None = None,
           mmr_lambda: float = 0.7, expand: bool = True, coverage_query: str | None = None) -> dict:
    """Kembalikan {'hits': [Hit], 'confidence': float, 'answerable': bool, 'expanded': str}."""
    idx = index.load()
    empty = {"hits": [], "confidence": 0.0, "answerable": False, "expanded": query, "candidates": 0}
    if not idx or not idx["chunks"] or not query.strip():
        return empty
    q = expand_query(query) if expand else query
    chunks = idx["chunks"]
    mask = np.array([_passes(c, filters) for c in chunks])
    if not mask.any():
        return {**empty, "expanded": q}
    w = cosine_similarity(idx["word_vec"].transform([q]), idx["word_mat"]).ravel()
    ch = cosine_similarity(idx["char_vec"].transform([q]), idx["char_mat"]).ravel()
    toks = index.tokenize(q)
    b = np.asarray(idx["bm25"].get_scores(toks), dtype=float) if toks else np.zeros(len(chunks))
    b = np.clip(b, 0, None)
    bn = b / (b + BM25_K)
    # char n-gram rentan skor dasar tinggi; kurangi baseline agar tidak menggelembungkan keyakinan
    chn = np.clip((ch - 0.05) / 0.95, 0, None)
    hybrid = W_WORD * w + W_CHAR * chn + W_BM25 * bn
    hybrid[~mask] = -1
    if toks and not w.any() and not b.any():
        hybrid[mask] = np.minimum(hybrid[mask], 0.05)  # tak ada kata yang cocok sama sekali
    order = [i for i in np.argsort(-hybrid) if hybrid[i] > 0][: max(top_k * 4, 20)]
    if not order:
        return {**empty, "expanded": q}
    # MMR: seimbangkan relevansi vs kebaruan untuk membuang potongan yang nyaris sama
    sims = cosine_similarity(idx["word_mat"][order])
    selected: list[int] = []
    cand = list(range(len(order)))
    while cand and len(selected) < top_k:
        best, best_val = None, -1e9
        for ci in cand:
            red = max((sims[ci, s] for s in selected), default=0.0)
            if red > 0.85:  # duplikat praktis
                continue
            val = mmr_lambda * hybrid[order[ci]] - (1 - mmr_lambda) * red
            if val > best_val:
                best, best_val = ci, val
        if best is None:
            break
        selected.append(best)
        cand.remove(best)
    hits = []
    for n, ci in enumerate(selected, 1):
        i = order[ci]
        c = chunks[i]
        hits.append(Hit(chunk_id=c["id"], doc_id=c["doc_id"], title=c["title"], category=c["category"], tags=c["tags"],
                        text=c["text"], score=float(hybrid[i]), chunk_index=c["idx"], start=c["start"] or 0,
                        end=c["end"] or 0, label=f"S{n}",
                        parts={"tfidf_word": round(float(w[i]), 4), "tfidf_char": round(float(ch[i]), 4), "bm25": round(float(b[i]), 3)}))
    conf = 0.0
    coverage = 0.0
    if hits:
        # Cakupan kueri berbobot IDF: berapa bagian "informasi" kueri asli yang muncul di potongan terbaik.
        # Kata yang tidak pernah ada di KB (mis. "bitcoin") mendapat IDF maksimum sehingga menurunkan keyakinan.
        idf = idx["bm25"].idf
        max_idf = max(idf.values()) if idf else 1.0
        qt = list(dict.fromkeys(index.tokenize(coverage_query or query)))
        top_toks = set(index.tokenize(f"{hits[0].title} {hits[0].text}"))
        if qt:
            total = sum(max(idf.get(t, max_idf), 0.1) for t in qt)
            got = sum(max(idf.get(t, max_idf), 0.1) for t in qt if _covered(t, top_toks))
            coverage = got / total if total else 0.0
        else:
            coverage = 1.0
        conf = hits[0].score * (coverage ** 0.5)
    return {"hits": hits, "confidence": round(conf, 4), "coverage": round(coverage, 3),
            "answerable": conf >= threshold and bool(hits), "expanded": q, "candidates": int(mask.sum())}


def _covered(tok: str, toks: set[str]) -> bool:
    """Cocok persis, atau sebagai bagian kata berimbuhan (lapor ~ dilaporkan, bayar ~ dibayarkan)."""
    if tok in toks:
        return True
    return len(tok) >= 4 and any(tok in t for t in toks if len(t) > len(tok))


def confidence_label(conf: float, threshold: float) -> tuple[str, str]:
    """(label, level) — level dipakai untuk warna badge."""
    if conf < threshold:
        return "Tidak ditemukan", "none"
    if conf >= max(0.35, threshold * 2.5):
        return "Tinggi", "high"
    if conf >= max(0.2, threshold * 1.5):
        return "Sedang", "mid"
    return "Rendah", "low"
