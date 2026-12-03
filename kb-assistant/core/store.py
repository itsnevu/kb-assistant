"""Satu-satunya pintu akses data: dokumen, versi, chunk, sesi, pesan, feedback, log.

Penyimpanan: SQLite (data/kb.sqlite3, mode WAL, transaksi atomik) + JSONL
(data/knowledge_log.jsonl, jejak audit append-only). Berkas JSON/pickle ditulis
atomik (tmp lalu rename) lewat core.config.atomic_write_*.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone

from core import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'Umum', tags TEXT NOT NULL DEFAULT '[]',
  owner TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_doc_sha ON documents(sha256);
CREATE TABLE IF NOT EXISTS doc_versions (
  doc_id TEXT NOT NULL, version INTEGER NOT NULL, title TEXT, content TEXT,
  category TEXT, tags TEXT, owner TEXT, source TEXT, sha256 TEXT, saved_at TEXT,
  PRIMARY KEY (doc_id, version)
);
CREATE TABLE IF NOT EXISTS chunks (
  id TEXT PRIMARY KEY, doc_id TEXT NOT NULL, idx INTEGER NOT NULL,
  text TEXT NOT NULL, tokens INTEGER NOT NULL, start INTEGER, end INTEGER,
  doc_version INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_chunk_doc ON chunks(doc_id);
CREATE TABLE IF NOT EXISTS sessions (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, created_at TEXT NOT NULL,
  pinned INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS messages (
  id TEXT PRIMARY KEY, session_id TEXT NOT NULL, role TEXT NOT NULL,
  content TEXT NOT NULL, citations TEXT NOT NULL DEFAULT '[]',
  confidence REAL, latency_ms INTEGER, provider TEXT, created_at TEXT NOT NULL,
  extra TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_msg_session ON messages(session_id);
CREATE TABLE IF NOT EXISTS feedback (
  message_id TEXT PRIMARY KEY, rating INTEGER NOT NULL, note TEXT,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS gaps (
  key TEXT PRIMARY KEY, question TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'Terbuka',
  owner TEXT NOT NULL DEFAULT '', note TEXT NOT NULL DEFAULT '', doc_id TEXT, updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS query_log (
  id TEXT PRIMARY KEY, ts TEXT NOT NULL, session_id TEXT, message_id TEXT,
  question TEXT NOT NULL, rewritten TEXT, n_hits INTEGER, confidence REAL,
  answered INTEGER NOT NULL, provider TEXT, mode TEXT, latency_ms INTEGER,
  top_doc TEXT, filters TEXT NOT NULL DEFAULT '{}'
);
"""


class StoreError(Exception):
    """Kesalahan yang pesannya aman ditampilkan ke pengguna."""


class DuplicateError(StoreError):
    def __init__(self, existing: dict):
        self.existing = existing
        where = " (ada di Trash)" if existing.get("deleted_at") else ""
        super().__init__(f"Duplikat: isi identik dengan dokumen \"{existing['title']}\"{where}.")


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_text(text: str) -> str:
    return hashlib.sha256(normalize(text).encode("utf-8")).hexdigest()


def normalize(text: str) -> str:
    return "\n".join(line.rstrip() for line in text.replace("\r\n", "\n").strip().split("\n"))


def db_path():
    return config.data_dir() / "kb.sqlite3"


GAP_STATUSES = ["Terbuka", "Ditugaskan", "Selesai", "Diabaikan"]


def _migrate(c) -> None:
    """Migrasi skema ringan untuk database lama (idempoten)."""
    cols = {r[1] for r in c.execute("PRAGMA table_info(documents)")}
    if "reviewed_at" not in cols:
        c.execute("ALTER TABLE documents ADD COLUMN reviewed_at TEXT")


@contextmanager
def conn():
    c = sqlite3.connect(db_path(), timeout=15)
    c.row_factory = sqlite3.Row
    try:
        c.execute("PRAGMA journal_mode=WAL")
        c.executescript(SCHEMA)
        _migrate(c)
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def _doc(row) -> dict | None:
    if row is None:
        return None
    d = dict(row)
    d["tags"] = json.loads(d.get("tags") or "[]")
    return d


def clean_tags(tags) -> list[str]:
    if isinstance(tags, str):
        tags = tags.split(",")
    out = []
    for t in tags or []:
        t = str(t).strip().lower()
        if t and t not in out:
            out.append(t[:40])
    return out[:20]


def _validate(title: str, content: str) -> tuple[str, str]:
    title = (title or "").strip()
    content = normalize(content or "")
    if not content:
        raise StoreError("Isi dokumen kosong, tidak ada teks yang bisa disimpan.")
    if len(content) > config.MAX_DOC_CHARS:
        raise StoreError(
            f"Dokumen terlalu panjang ({len(content):,} karakter). Batas {config.MAX_DOC_CHARS:,} karakter; pecah menjadi beberapa dokumen."
        )
    if not title:
        title = content.split("\n", 1)[0][:80]
    return title[:200], content


# ---------------------------------------------------------------- dokumen
def find_by_sha(sha: str) -> dict | None:
    with conn() as c:
        return _doc(c.execute("SELECT * FROM documents WHERE sha256=? ORDER BY deleted_at IS NOT NULL LIMIT 1", (sha,)).fetchone())


def add_document(title: str, content: str, category: str = "Umum", tags=None, owner: str = "", source: str = "") -> dict:
    title, content = _validate(title, content)
    sha = sha256_text(content)
    existing = find_by_sha(sha)
    if existing:
        raise DuplicateError(existing)
    ts = now()
    doc = {
        "id": uuid.uuid4().hex[:12], "title": title, "content": content,
        "category": (category or "Umum").strip()[:60] or "Umum", "tags": clean_tags(tags),
        "owner": (owner or "").strip()[:80], "source": (source or "").strip()[:500],
        "sha256": sha, "version": 1, "created_at": ts, "updated_at": ts, "deleted_at": None, "reviewed_at": None,
    }
    with conn() as c:
        c.execute(
            "INSERT INTO documents (id,title,content,category,tags,owner,source,sha256,version,created_at,updated_at,deleted_at) "
            "VALUES (:id,:title,:content,:category,:tags,:owner,:source,:sha256,:version,:created_at,:updated_at,:deleted_at)",
            {**doc, "tags": json.dumps(doc["tags"])},
        )
    return doc


def get_document(doc_id: str) -> dict | None:
    with conn() as c:
        return _doc(c.execute("SELECT * FROM documents WHERE id=?", (doc_id,)).fetchone())


def list_documents(deleted: bool = False, category: str | None = None, query: str | None = None) -> list[dict]:
    sql = "SELECT * FROM documents WHERE deleted_at IS " + ("NOT NULL" if deleted else "NULL")
    args: list = []
    if category:
        sql += " AND category=?"
        args.append(category)
    if query:
        sql += " AND (title LIKE ? OR tags LIKE ? OR owner LIKE ?)"
        args += [f"%{query}%"] * 3
    sql += " ORDER BY " + ("deleted_at DESC" if deleted else "updated_at DESC")
    with conn() as c:
        return [_doc(r) for r in c.execute(sql, args).fetchall()]


def update_document(doc_id: str, **fields) -> dict:
    doc = get_document(doc_id)
    if not doc or doc["deleted_at"]:
        raise StoreError("Dokumen tidak ditemukan atau sudah dihapus.")
    new = {**doc, **{k: v for k, v in fields.items() if k in ("title", "content", "category", "tags", "owner", "source")}}
    new["title"], new["content"] = _validate(new["title"], new["content"])
    new["tags"] = clean_tags(new["tags"])
    new["sha256"] = sha256_text(new["content"])
    if new["sha256"] != doc["sha256"]:
        dup = find_by_sha(new["sha256"])
        if dup and dup["id"] != doc_id:
            raise DuplicateError(dup)
    changed = any(new[k] != doc[k] for k in ("title", "content", "category", "tags", "owner", "source"))
    if not changed:
        return doc
    with conn() as c:
        c.execute(
            "INSERT OR REPLACE INTO doc_versions VALUES (?,?,?,?,?,?,?,?,?,?)",
            (doc_id, doc["version"], doc["title"], doc["content"], doc["category"], json.dumps(doc["tags"]),
             doc["owner"], doc["source"], doc["sha256"], now()),
        )
        new["version"] = doc["version"] + 1
        new["updated_at"] = now()
        c.execute(
            "UPDATE documents SET title=?,content=?,category=?,tags=?,owner=?,source=?,sha256=?,version=?,updated_at=? WHERE id=?",
            (new["title"], new["content"], new["category"], json.dumps(new["tags"]), new["owner"], new["source"],
             new["sha256"], new["version"], new["updated_at"], doc_id),
        )
    return new


def list_versions(doc_id: str) -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT * FROM doc_versions WHERE doc_id=? ORDER BY version DESC", (doc_id,)).fetchall()
    return [_doc(r) for r in rows]


def restore_version(doc_id: str, version: int) -> dict:
    with conn() as c:
        row = c.execute("SELECT * FROM doc_versions WHERE doc_id=? AND version=?", (doc_id, version)).fetchone()
    if not row:
        raise StoreError("Versi tidak ditemukan.")
    v = _doc(row)
    return update_document(doc_id, title=v["title"], content=v["content"], category=v["category"],
                           tags=v["tags"], owner=v["owner"], source=v["source"])


def soft_delete(doc_ids) -> int:
    ids = [doc_ids] if isinstance(doc_ids, str) else list(doc_ids)
    with conn() as c:
        n = 0
        for i in ids:
            n += c.execute("UPDATE documents SET deleted_at=? WHERE id=? AND deleted_at IS NULL", (now(), i)).rowcount
    return n


def restore(doc_ids) -> int:
    ids = [doc_ids] if isinstance(doc_ids, str) else list(doc_ids)
    with conn() as c:
        return sum(c.execute("UPDATE documents SET deleted_at=NULL WHERE id=?", (i,)).rowcount for i in ids)


def purge(doc_ids) -> int:
    ids = [doc_ids] if isinstance(doc_ids, str) else list(doc_ids)
    with conn() as c:
        n = 0
        for i in ids:
            n += c.execute("DELETE FROM documents WHERE id=? AND deleted_at IS NOT NULL", (i,)).rowcount
            c.execute("DELETE FROM doc_versions WHERE doc_id=?", (i,))
            c.execute("DELETE FROM chunks WHERE doc_id=?", (i,))
    return n


def set_category(doc_ids, category: str) -> int:
    n = 0
    for i in doc_ids:
        d = get_document(i)
        if d and d["category"] != category:
            update_document(i, category=category)
            n += 1
    return n


def add_tag(doc_ids, tag: str) -> int:
    n = 0
    for i in doc_ids:
        d = get_document(i)
        if d and tag.strip().lower() not in d["tags"]:
            update_document(i, tags=d["tags"] + [tag])
            n += 1
    return n


def categories() -> list[str]:
    with conn() as c:
        return [r[0] for r in c.execute("SELECT DISTINCT category FROM documents WHERE deleted_at IS NULL ORDER BY category")]


def all_tags() -> list[str]:
    tags = set()
    for d in list_documents():
        tags.update(d["tags"])
    return sorted(tags)


# ---------------------------------------------------------------- chunk
def replace_chunks(doc_id: str, version: int, chunks: list[dict]) -> None:
    with conn() as c:
        c.execute("DELETE FROM chunks WHERE doc_id=?", (doc_id,))
        c.executemany(
            "INSERT INTO chunks VALUES (?,?,?,?,?,?,?,?)",
            [(f"{doc_id}-{ch['index']}", doc_id, ch["index"], ch["text"], ch["tokens"], ch["start"], ch["end"], version) for ch in chunks],
        )


def chunk_versions() -> dict[str, int]:
    with conn() as c:
        return {r[0]: r[1] for r in c.execute("SELECT doc_id, MAX(doc_version) FROM chunks GROUP BY doc_id")}


def delete_chunks_except(doc_ids: set[str]) -> int:
    with conn() as c:
        existing = {r[0] for r in c.execute("SELECT DISTINCT doc_id FROM chunks")}
        stale = existing - doc_ids
        for d in stale:
            c.execute("DELETE FROM chunks WHERE doc_id=?", (d,))
    return len(stale)


def list_chunks() -> list[dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT ch.id, ch.doc_id, ch.idx, ch.text, ch.tokens, ch.start, ch.end, d.title, d.category, d.tags, d.updated_at, d.created_at "
            "FROM chunks ch JOIN documents d ON d.id=ch.doc_id WHERE d.deleted_at IS NULL ORDER BY ch.doc_id, ch.idx"
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["tags"] = json.loads(d["tags"] or "[]")
        out.append(d)
    return out


# ---------------------------------------------------------------- sesi & pesan
def create_session(title: str = "Sesi baru") -> dict:
    s = {"id": uuid.uuid4().hex[:12], "title": title[:80], "created_at": now(), "pinned": 0}
    with conn() as c:
        c.execute("INSERT INTO sessions VALUES (:id,:title,:created_at,:pinned)", s)
    return s


def list_sessions() -> list[dict]:
    with conn() as c:
        return [dict(r) for r in c.execute("SELECT * FROM sessions ORDER BY pinned DESC, created_at DESC")]


def get_session(sid: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM sessions WHERE id=?", (sid,)).fetchone()
    return dict(r) if r else None


def update_session(sid: str, title: str | None = None, pinned: bool | None = None) -> None:
    with conn() as c:
        if title is not None:
            c.execute("UPDATE sessions SET title=? WHERE id=?", (title[:80], sid))
        if pinned is not None:
            c.execute("UPDATE sessions SET pinned=? WHERE id=?", (1 if pinned else 0, sid))


def delete_session(sid: str) -> None:
    with conn() as c:
        ids = [r[0] for r in c.execute("SELECT id FROM messages WHERE session_id=?", (sid,))]
        for i in ids:
            c.execute("DELETE FROM feedback WHERE message_id=?", (i,))
        c.execute("DELETE FROM messages WHERE session_id=?", (sid,))
        c.execute("DELETE FROM sessions WHERE id=?", (sid,))


def add_message(session_id: str, role: str, content: str, citations=None, confidence=None,
                latency_ms=None, provider=None, extra=None) -> dict:
    m = {"id": uuid.uuid4().hex[:12], "session_id": session_id, "role": role, "content": content,
         "citations": citations or [], "confidence": confidence, "latency_ms": latency_ms,
         "provider": provider, "created_at": now(), "extra": extra or {}}
    with conn() as c:
        c.execute("INSERT INTO messages VALUES (?,?,?,?,?,?,?,?,?,?)",
                  (m["id"], session_id, role, content, json.dumps(m["citations"], ensure_ascii=False), confidence,
                   latency_ms, provider, m["created_at"], json.dumps(m["extra"], ensure_ascii=False)))
    return m


def list_messages(session_id: str) -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT * FROM messages WHERE session_id=? ORDER BY created_at, rowid", (session_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["citations"] = json.loads(d["citations"] or "[]")
        d["extra"] = json.loads(d["extra"] or "{}")
        out.append(d)
    return out


def delete_message(message_id: str) -> None:
    with conn() as c:
        c.execute("DELETE FROM messages WHERE id=?", (message_id,))
        c.execute("DELETE FROM feedback WHERE message_id=?", (message_id,))


# ---------------------------------------------------------------- feedback & log
def set_feedback(message_id: str, rating: int, note: str = "") -> None:
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO feedback VALUES (?,?,?,?)", (message_id, int(rating), note[:500], now()))


def get_feedback(message_id: str) -> dict | None:
    with conn() as c:
        r = c.execute("SELECT * FROM feedback WHERE message_id=?", (message_id,)).fetchone()
    return dict(r) if r else None


def add_log(entry: dict) -> dict:
    e = {"id": uuid.uuid4().hex[:12], "ts": now(), "session_id": None, "message_id": None, "rewritten": None,
         "n_hits": 0, "confidence": 0.0, "answered": 0, "provider": None, "mode": None, "latency_ms": 0,
         "top_doc": None, "filters": {}}
    e.update(entry)
    with conn() as c:
        c.execute("INSERT INTO query_log VALUES (:id,:ts,:session_id,:message_id,:question,:rewritten,:n_hits,:confidence,:answered,:provider,:mode,:latency_ms,:top_doc,:filters)",
                  {**e, "answered": 1 if e["answered"] else 0, "filters": json.dumps(e["filters"], ensure_ascii=False)})
    # jejak audit append-only (JSONL)
    with open(config.data_dir() / "knowledge_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(e, ensure_ascii=False) + "\n")
    return e


def list_logs() -> list[dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT q.*, f.rating AS feedback, f.note AS feedback_note FROM query_log q "
            "LEFT JOIN feedback f ON f.message_id=q.message_id ORDER BY q.ts DESC"
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["filters"] = json.loads(d["filters"] or "{}")
        d["answered"] = bool(d["answered"])
        out.append(d)
    return out


def clear_logs() -> int:
    with conn() as c:
        n = c.execute("DELETE FROM query_log").rowcount
    p = config.data_dir() / "knowledge_log.jsonl"
    if p.exists():
        config.atomic_write_text(p, "")
    return n


# ---------------------------------------------------------------- statistik & backup
def stats() -> dict:
    with conn() as c:
        q = lambda s: c.execute(s).fetchone()[0]  # noqa: E731
        return {
            "documents": q("SELECT COUNT(*) FROM documents WHERE deleted_at IS NULL"),
            "trash": q("SELECT COUNT(*) FROM documents WHERE deleted_at IS NOT NULL"),
            "chunks": q("SELECT COUNT(*) FROM chunks ch JOIN documents d ON d.id=ch.doc_id WHERE d.deleted_at IS NULL"),
            "queries": q("SELECT COUNT(*) FROM query_log"),
            "unanswered": q("SELECT COUNT(*) FROM query_log WHERE answered=0"),
            "sessions": q("SELECT COUNT(*) FROM sessions"),
            "feedback_up": q("SELECT COUNT(*) FROM feedback WHERE rating>0"),
            "feedback_down": q("SELECT COUNT(*) FROM feedback WHERE rating<=0"),
        }


def category_counts() -> dict[str, int]:
    with conn() as c:
        return {r[0]: r[1] for r in c.execute("SELECT category, COUNT(*) FROM documents WHERE deleted_at IS NULL GROUP BY category ORDER BY 2 DESC")}


def export_backup() -> dict:
    with conn() as c:
        docs = [_doc(r) for r in c.execute("SELECT * FROM documents")]
        versions = [_doc(r) for r in c.execute("SELECT * FROM doc_versions")]
        sessions = [dict(r) for r in c.execute("SELECT * FROM sessions")]
        messages = [dict(r) for r in c.execute("SELECT * FROM messages")]
        fb = [dict(r) for r in c.execute("SELECT * FROM feedback")]
        logs = [dict(r) for r in c.execute("SELECT * FROM query_log")]
        gaps = [dict(r) for r in c.execute("SELECT * FROM gaps")]
    return {"format": "kb-assistant-backup", "version": 1, "exported_at": now(), "documents": docs,
            "doc_versions": versions, "sessions": sessions, "messages": messages, "feedback": fb, "query_log": logs, "gaps": gaps}


def _clean_backup_doc(d, i: int) -> dict:
    """Validasi + normalisasi satu dokumen backup; tolak data yang akan merusak aplikasi."""
    if not isinstance(d, dict):
        raise StoreError(f"Dokumen ke-{i + 1} di backup bukan objek.")
    missing = [k for k in ("id", "title", "content", "created_at", "updated_at") if not d.get(k)]
    if missing:
        raise StoreError(f"Dokumen ke-{i + 1} di backup tidak lengkap (kosong: {', '.join(missing)}).")
    for k in ("id", "title", "content", "created_at", "updated_at"):
        if not isinstance(d[k], str):
            raise StoreError(f"Dokumen ke-{i + 1}: field '{k}' harus teks.")
    content = normalize(d["content"])
    if len(content) > config.MAX_DOC_CHARS:
        raise StoreError(f"Dokumen ke-{i + 1} melebihi {config.MAX_DOC_CHARS:,} karakter.")
    tags = d.get("tags", [])
    try:
        version = max(1, int(d.get("version", 1)))
    except (TypeError, ValueError):
        version = 1
    return {**d, "id": d["id"][:40], "title": d["title"][:200], "content": content,
            "category": str(d.get("category") or "Umum")[:60], "tags": clean_tags(tags if isinstance(tags, (list, str)) else []),
            "owner": str(d.get("owner") or "")[:80], "source": str(d.get("source") or "")[:500],
            "sha256": sha256_text(content), "version": version,
            "deleted_at": d.get("deleted_at") if isinstance(d.get("deleted_at"), str) else None,
            "reviewed_at": d.get("reviewed_at") if isinstance(d.get("reviewed_at"), str) else None}


def import_backup(data: dict) -> dict:
    if not isinstance(data, dict) or data.get("format") != "kb-assistant-backup":
        raise StoreError("Berkas bukan backup kb-assistant yang valid (field 'format' tidak cocok).")
    for key in ("documents", "doc_versions", "sessions", "messages", "feedback", "query_log", "gaps"):
        if not isinstance(data.get(key, []), list):
            raise StoreError(f"Bagian '{key}' di backup harus berupa daftar.")
    data = {**data, "documents": [_clean_backup_doc(d, i) for i, d in enumerate(data.get("documents", []))]}
    try:
        return _import_rows(data)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        raise StoreError(f"Backup rusak atau tidak lengkap ({type(e).__name__}: {e}). Tidak ada data yang diimpor.") from e


def _import_rows(data: dict) -> dict:
    res = {"documents": 0, "skipped": 0, "sessions": 0, "messages": 0, "logs": 0}
    with conn() as c:
        for d in data.get("documents", []):
            if c.execute("SELECT 1 FROM documents WHERE id=? OR sha256=?", (d["id"], d["sha256"])).fetchone():
                res["skipped"] += 1
                continue
            c.execute("INSERT INTO documents (id,title,content,category,tags,owner,source,sha256,version,created_at,updated_at,"
                      "deleted_at,reviewed_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (d["id"], d["title"], d["content"], d.get("category", "Umum"), json.dumps(d.get("tags", [])),
                       d.get("owner", ""), d.get("source", ""), d["sha256"], d.get("version", 1),
                       d["created_at"], d["updated_at"], d.get("deleted_at"), d.get("reviewed_at")))
            res["documents"] += 1
        for v in data.get("doc_versions", []):
            c.execute("INSERT OR IGNORE INTO doc_versions VALUES (?,?,?,?,?,?,?,?,?,?)",
                      (v["doc_id"], v["version"], v["title"], v["content"], v["category"], json.dumps(v.get("tags", [])),
                       v.get("owner", ""), v.get("source", ""), v.get("sha256", ""), v.get("saved_at", now())))
        for s in data.get("sessions", []):
            res["sessions"] += c.execute("INSERT OR IGNORE INTO sessions VALUES (?,?,?,?)",
                                         (s["id"], s["title"], s["created_at"], s.get("pinned", 0))).rowcount
        for m in data.get("messages", []):
            res["messages"] += c.execute("INSERT OR IGNORE INTO messages VALUES (?,?,?,?,?,?,?,?,?,?)",
                                         (m["id"], m["session_id"], m["role"], m["content"], m.get("citations", "[]"),
                                          m.get("confidence"), m.get("latency_ms"), m.get("provider"), m["created_at"],
                                          m.get("extra", "{}"))).rowcount
        for f in data.get("feedback", []):
            c.execute("INSERT OR IGNORE INTO feedback VALUES (?,?,?,?)", (f["message_id"], f["rating"], f.get("note"), f["created_at"]))
        for q in data.get("query_log", []):
            res["logs"] += c.execute("INSERT OR IGNORE INTO query_log VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                                     (q["id"], q["ts"], q.get("session_id"), q.get("message_id"), q["question"], q.get("rewritten"),
                                      q.get("n_hits", 0), q.get("confidence", 0), q.get("answered", 0), q.get("provider"),
                                      q.get("mode"), q.get("latency_ms", 0), q.get("top_doc"), q.get("filters", "{}"))).rowcount
        for g in data.get("gaps", []):
            c.execute("INSERT OR IGNORE INTO gaps VALUES (?,?,?,?,?,?,?)", (g["key"], g["question"], g.get("status", "Terbuka"),
                      g.get("owner", ""), g.get("note", ""), g.get("doc_id"), g.get("updated_at", now())))
    return res


# ---------------------------------------------------------------- pemeliharaan pengetahuan
def mark_reviewed(doc_ids, when: str | None = None) -> int:
    """Tandai dokumen sudah ditinjau pemiliknya (isi masih valid) tanpa membuat versi baru."""
    ids = [doc_ids] if isinstance(doc_ids, str) else list(doc_ids)
    with conn() as c:
        return sum(c.execute("UPDATE documents SET reviewed_at=? WHERE id=?", (when or now(), i)).rowcount for i in ids)


def last_checked(d: dict) -> str:
    return max(d.get("updated_at") or "", d.get("reviewed_at") or "")


def review_due(months: int) -> list[dict]:
    """Dokumen aktif yang belum diperbarui/ditinjau lebih dari `months` bulan, paling lama dulu."""
    from datetime import timedelta

    cutoff = (datetime.now(timezone.utc) - timedelta(days=30 * months)).isoformat()
    due = [d for d in list_documents() if last_checked(d) < cutoff]
    return sorted(due, key=last_checked)


# ---------------------------------------------------------------- celah pengetahuan (gap)
def list_gaps() -> dict[str, dict]:
    with conn() as c:
        return {r["key"]: dict(r) for r in c.execute("SELECT * FROM gaps")}


def set_gap(key: str, question: str, status: str | None = None, owner: str | None = None,
            note: str | None = None, doc_id: str | None = None) -> dict:
    if status is not None and status not in GAP_STATUSES:
        raise StoreError(f"Status tidak dikenal: {status}")
    cur = list_gaps().get(key) or {"key": key, "question": question, "status": "Terbuka", "owner": "", "note": "", "doc_id": None}
    for k, v in (("status", status), ("owner", owner), ("note", note), ("doc_id", doc_id)):
        if v is not None:
            cur[k] = v.strip()[:200] if isinstance(v, str) else v
    cur["updated_at"] = now()
    with conn() as c:
        c.execute("INSERT OR REPLACE INTO gaps VALUES (:key,:question,:status,:owner,:note,:doc_id,:updated_at)", cur)
    return cur


def set_timestamps(doc_id: str, ts: str) -> None:
    """Set created_at/updated_at (dipakai seed & impor data historis)."""
    with conn() as c:
        c.execute("UPDATE documents SET created_at=?, updated_at=? WHERE id=?", (ts, ts, doc_id))
