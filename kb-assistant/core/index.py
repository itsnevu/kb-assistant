"""Indeks pencarian: chunking inkremental, TF-IDF word+char, BM25, deteksi stale."""
from __future__ import annotations

import hashlib
import pickle
import re
import time
from datetime import datetime, timezone

from rank_bm25 import BM25Okapi
from sklearn.feature_extraction.text import TfidfVectorizer

from core import chunker, config, store

STOPWORDS = set(
    """yang dan di ke dari untuk dengan pada adalah ini itu atau dalam oleh akan tidak juga sebagai karena bisa dapat
    harus agar jika maka saat setelah sebelum ada para serta tersebut secara bagi hingga sampai per tiap setiap
    the a an of to in is are for on and or apa bagaimana berapa siapa kapan mana mengapa kenapa saya kami kita
    harus dilakukan lakukan cara perlu mohon tolong boleh apakah bagaimanakah adakah gimana dong nya sih jika kalau""".split()
)
WORD_RE = re.compile(r"[a-z0-9]+(?:[.,][0-9]+)?", re.UNICODE)


_SUFFIXES = ("kannya", "annya", "kan", "an", "nya", "lah", "kah")
_PREFIXES = ("memper", "diper", "mem", "men", "meng", "meny", "me", "ber", "di", "ter", "peng", "peny", "pem", "pen", "pe", "per", "se", "ke")
_VOWELS = set("aiueo")


def stem(tok: str) -> str:
    """Stemmer Indonesia ringan (buang satu sufiks + satu prefiks umum), sisakan akar minimal 4 huruf.

    Bukan algoritma Nazief-Adriani penuh; cukup untuk menyamakan dibawa~bawa, dilaporkan~lapor, pengajuan~aju(an).
    """
    if tok.isdigit() or len(tok) <= 4:
        return tok
    for s in _SUFFIXES:
        if tok.endswith(s) and len(tok) - len(s) >= 4:
            tok = tok[: -len(s)]
            break
    # Peluluhan nasal: meminjam→pinjam, menulis→tulis, menyimpan→simpan, peminjaman→pinjam, penyimpanan→simpan
    for pre, sub in (("meny", "s"), ("peny", "s"), ("mem", "p"), ("pem", "p"), ("men", "t"), ("pen", "t")):
        if tok.startswith(pre) and len(tok) >= len(pre) + 3 and tok[len(pre)] in _VOWELS:
            return sub + tok[len(pre):]
    for p in sorted(_PREFIXES, key=len, reverse=True):
        if tok.startswith(p) and len(tok) - len(p) >= 3:
            return tok[len(p):]
    return tok


def tokenize(text: str) -> list[str]:
    return [stem(t) for t in WORD_RE.findall(text.lower()) if t not in STOPWORDS and (len(t) > 1 or t.isdigit())]


def index_path():
    return config.data_dir() / "index.pkl"


def signature() -> str:
    """Sidik jari isi KB aktif: berubah bila dokumen ditambah/diubah/dihapus."""
    docs = store.list_documents()
    raw = "|".join(sorted(f"{d['id']}:{d['version']}" for d in docs))
    return hashlib.sha1(raw.encode()).hexdigest()


_cache: dict = {"mtime": None, "index": None}


def load():
    p = index_path()
    if not p.exists():
        return None
    mtime = p.stat().st_mtime
    if _cache["mtime"] != mtime:
        try:
            with open(p, "rb") as f:
                _cache["index"] = pickle.load(f)
            _cache["mtime"] = mtime
        except Exception:
            return None  # indeks korup -> anggap belum ada, akan dibangun ulang
    return _cache["index"]


def is_stale() -> bool:
    idx = load()
    return idx is None or idx["signature"] != signature()


def refresh(force: bool = False) -> dict:
    """Bangun/segarkan indeks. Hanya dokumen yang berubah yang di-chunk ulang."""
    t0 = time.perf_counter()
    docs = store.list_documents()
    live_ids = {d["id"] for d in docs}
    have = store.chunk_versions()
    rechunked = 0
    for d in docs:
        if force or have.get(d["id"]) != d["version"]:
            store.replace_chunks(d["id"], d["version"], chunker.chunk_text(d["content"]))
            rechunked += 1
    removed = store.delete_chunks_except(live_ids)
    chunks = store.list_chunks()
    idx = {
        "signature": signature(), "built_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "chunks": chunks, "n_docs": len(docs), "word_vec": None, "word_mat": None,
        "char_vec": None, "char_mat": None, "bm25": None,
    }
    if chunks:
        texts = [f"{c['title']}\n{c['text']}" for c in chunks]
        wv = TfidfVectorizer(tokenizer=tokenize, token_pattern=None, lowercase=False, ngram_range=(1, 2), sublinear_tf=True, min_df=1)
        cv = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
        idx["word_vec"], idx["word_mat"] = wv, wv.fit_transform(texts)
        idx["char_vec"], idx["char_mat"] = cv, cv.fit_transform(texts)
        idx["bm25"] = BM25Okapi([tokenize(t) or ["_"] for t in texts])
    config.atomic_write_bytes(index_path(), pickle.dumps(idx))
    _cache["mtime"] = None
    return {"documents": len(docs), "chunks": len(chunks), "rechunked": rechunked, "removed": removed,
            "seconds": round(time.perf_counter() - t0, 3)}


def ensure_fresh() -> dict | None:
    """Segarkan otomatis bila stale. Mengembalikan ringkasan bila terjadi rebuild."""
    if is_stale():
        return refresh()
    return None


def stats() -> dict:
    idx = load()
    if not idx:
        return {"built": False, "stale": True, "chunks": 0, "documents": 0, "vocab": 0, "built_at": None, "avg_tokens": 0}
    ch = idx["chunks"]
    return {
        "built": True, "stale": idx["signature"] != signature(), "chunks": len(ch), "documents": idx["n_docs"],
        "vocab": len(idx["word_vec"].vocabulary_) if idx["word_vec"] else 0, "built_at": idx["built_at"],
        "avg_tokens": round(sum(c["tokens"] for c in ch) / len(ch), 1) if ch else 0,
        "size_kb": round(index_path().stat().st_size / 1024, 1),
    }
