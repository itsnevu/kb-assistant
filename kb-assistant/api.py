"""HTTP API (FastAPI) di atas core/ — dipakai frontend Next.js.

Jalankan:  uvicorn api:app --port 8000
Admin: POST /auth/login → token; kirim di header `x-admin-token` untuk endpoint admin.
"""
from __future__ import annotations

import importlib
import importlib.metadata as md
import json
import platform
import secrets
import sys
import uuid

from fastapi import Body, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response, StreamingResponse

from core import answer, auth, config, evaluate, index, ingest, logs, providers, store

app = FastAPI(title="KB Assistant API")


def _autoseed() -> None:
    """KB_AUTOSEED=1 (mis. di VPS/Docker yang disk-nya kosong): muat dokumen contoh sekali."""
    import os
    marker = config.data_dir() / ".seeded"
    if os.environ.get("KB_AUTOSEED") != "1" or marker.exists():
        return
    s = store.stats()
    if s["documents"] == 0 and s["trash"] == 0:
        from scripts import seed

        seed.load()
        index.refresh()
    marker.write_text(store.now(), encoding="utf-8")


_autoseed()
_tokens: set[str] = set()

DEFAULT_CATS = ["Umum", "HR", "Keuangan", "Pengadaan", "Risiko", "Keamanan Informasi", "TI", "Kepatuhan",
                "Manajemen Pengetahuan"]


@app.exception_handler(store.StoreError)
async def _store_error(_: Request, e: store.StoreError):
    return JSONResponse({"detail": str(e)}, status_code=400)


@app.exception_handler(ingest.IngestError)
async def _ingest_error(_: Request, e: ingest.IngestError):
    return JSONResponse({"detail": str(e)}, status_code=400)


def require_admin(token: str | None) -> None:
    if not token or token not in _tokens:
        raise HTTPException(401, "Butuh login admin.")


def _cfg_public() -> dict:
    cfg = config.load_config()
    out = {k: v for k, v in cfg.items() if k not in ("admin_hash", "api_keys")}
    out["saved_keys"] = sorted(cfg["api_keys"])
    out["default_password"] = auth.uses_default_password(cfg)
    return out


# ------------------------------------------------------------------ auth
@app.post("/auth/login")
def login(request: Request, password: str = Body(..., embed=True)):
    ok, msg = auth.verify(password, client=request.client.host if request.client else "local")
    if not ok:
        raise HTTPException(401, msg)
    tok = secrets.token_urlsafe(24)
    _tokens.add(tok)
    return {"token": tok, "message": msg}


@app.get("/auth/check")
def auth_check(x_admin_token: str | None = Header(None)):
    return {"admin": bool(x_admin_token and x_admin_token in _tokens)}


@app.post("/auth/password")
def change_password(old: str = Body(...), new: str = Body(...), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    ok, msg = auth.change_password(old, new)
    if not ok:
        raise HTTPException(400, msg)
    return {"message": msg}


# ------------------------------------------------------------------ dashboard
@app.get("/dashboard")
def dashboard():
    cfg = config.load_config()
    cov = logs.coverage_daily()
    return {
        "stats": store.stats(), "index": index.stats(), "categories": store.category_counts(),
        "unanswered": logs.unanswered(5),
        "coverage": [{"date": str(d), "answered": int(r["Terjawab"]), "unanswered": int(r["Tak terjawab"])}
                     for d, r in cov.iterrows()],
        "review_due": [_doc_brief(d) for d in store.review_due(cfg["review_months"])][:5],
        "recent": [_doc_brief(d) for d in store.list_documents()[:5]],
        "provider": {"key": cfg["provider"], "model": cfg["model"],
                     "configured": providers.get(cfg["provider"]).is_configured(cfg)},
    }


def _doc_brief(d: dict) -> dict:
    return {k: d.get(k) for k in ("id", "title", "category", "tags", "owner", "source", "version", "created_at",
                                  "updated_at", "deleted_at", "reviewed_at")} | {"chars": len(d.get("content") or ""),
                                                                                  "last_checked": store.last_checked(d)}


# ------------------------------------------------------------------ chat
@app.get("/sessions")
def sessions():
    return store.list_sessions()


@app.post("/sessions")
def new_session():
    return store.create_session()


@app.patch("/sessions/{sid}")
def patch_session(sid: str, title: str | None = Body(None), pinned: bool | None = Body(None)):
    store.update_session(sid, title=title, pinned=pinned)
    return store.get_session(sid)


@app.delete("/sessions/{sid}")
def del_session(sid: str):
    store.delete_session(sid)
    return {"ok": True}


@app.get("/sessions/{sid}/messages")
def messages(sid: str):
    out = store.list_messages(sid)
    for m in out:
        fb = store.get_feedback(m["id"]) if m["role"] == "assistant" else None
        m["feedback"] = fb["rating"] if fb else None
    return out


@app.post("/chat")
def chat(session_id: str = Body(...), question: str = Body(...), filters: dict | None = Body(None),
         regenerate_id: str | None = Body(None)):
    """Stream NDJSON: {type:'meta'} → {type:'token', t} … → {type:'done', message}."""
    question = (question or "").strip()
    if not question:
        raise HTTPException(400, "Pertanyaan kosong.")
    if not store.get_session(session_id):
        raise HTTPException(404, "Sesi tidak ditemukan.")
    if regenerate_id:
        store.delete_message(regenerate_id)
        history = store.list_messages(session_id)
        if history and history[-1]["role"] == "user":
            history = history[:-1]
    else:
        history = store.list_messages(session_id)
        store.add_message(session_id, "user", question)
    cfg = config.load_config()
    f = _filters(filters)

    def gen():
        prep = answer.prepare(question, history, cfg, f)
        label, level = _conf(prep, cfg)
        yield json.dumps({"type": "meta", "confidence": prep["confidence"], "label": label, "level": level}) + "\n"
        for tok in answer.stream_answer(prep, history, cfg):
            yield json.dumps({"type": "token", "t": tok}, ensure_ascii=False) + "\n"
        msg = answer.finalize(prep, session_id, history)
        if not history:
            store.update_session(session_id, title=question[:60])
        msg["feedback"] = None
        yield json.dumps({"type": "done", "message": msg}, ensure_ascii=False) + "\n"

    return StreamingResponse(gen(), media_type="application/x-ndjson", headers={"Cache-Control": "no-cache"})


def _conf(prep: dict, cfg: dict) -> tuple[str, str]:
    from core import retrieve
    return retrieve.confidence_label(prep["confidence"], cfg["threshold"])


def _filters(f: dict | None) -> dict | None:
    if not f:
        return None
    out = {k: v for k, v in f.items() if v}
    return out or None


@app.post("/messages/{mid}/feedback")
def feedback(mid: str, rating: int = Body(..., embed=True)):
    store.set_feedback(mid, 1 if rating > 0 else 0)
    return {"ok": True}


@app.post("/messages/{mid}/faq")
def save_faq(mid: str, question: str = Body(..., embed=True)):
    with store.conn() as c:
        row = c.execute("SELECT session_id FROM messages WHERE id=?", (mid,)).fetchone()
    if not row:
        raise HTTPException(404, "Pesan tidak ditemukan.")
    msg = next(m for m in store.list_messages(row["session_id"]) if m["id"] == mid)
    try:
        doc = answer.save_as_faq(question, msg)
    except store.DuplicateError:
        raise HTTPException(409, "FAQ dengan isi yang sama sudah ada.")
    return _doc_brief(doc)


@app.get("/filters")
def filters():
    return {"categories": sorted(set(DEFAULT_CATS) | set(store.categories())), "doc_categories": store.categories(),
            "tags": store.all_tags()}


# ------------------------------------------------------------------ documents
@app.get("/documents")
def documents(deleted: bool = False, category: str | None = None, q: str | None = None):
    months = config.load_config()["review_months"]
    due = {d["id"] for d in store.review_due(months)}
    return [_doc_brief(d) | {"review_due": d["id"] in due} for d in store.list_documents(deleted, category, q)]


@app.get("/documents/{doc_id}")
def document(doc_id: str):
    d = store.get_document(doc_id)
    if not d:
        raise HTTPException(404, "Dokumen tidak ditemukan.")
    return d | {"versions": store.list_versions(doc_id)}


def _save(title, content, category, tags, owner, source, gap) -> dict:
    try:
        d = store.add_document(title=title, content=content, category=category or "Umum", tags=tags, owner=owner,
                               source=source)
    except store.DuplicateError as e:
        return {"status": "dup", "message": f"{e} Dokumen tidak disimpan ulang."}
    except store.StoreError as e:
        return {"status": "err", "message": str(e)}
    if gap:
        store.set_gap(logs.gap_key(gap), gap, status="Selesai", doc_id=d["id"], note=f"Dijawab oleh dokumen: {d['title']}")
    return {"status": "ok", "message": f"Tersimpan sebagai \"{d['title']}\" ({len(d['content']):,} karakter)", "id": d["id"]}


@app.post("/documents")
def add_text(title: str = Body(""), content: str = Body(...), category: str = Body("Umum"), tags: str = Body(""),
             owner: str = Body(""), source: str = Body(""), gap: str | None = Body(None)):
    r = _save(title, content, category, tags, owner, source, gap)
    if r["status"] == "ok":
        r["index"] = index.refresh()
    return r


@app.post("/documents/upload")
async def upload(files: list[UploadFile] = File(...), title: str = Form(""), category: str = Form("Umum"),
                 tags: str = Form(""), owner: str = Form(""), source: str = Form(""), gap: str = Form("")):
    if len(files) > config.MAX_BATCH_FILES:
        raise HTTPException(400, f"Terlalu banyak berkas ({len(files)}). Maksimal {config.MAX_BATCH_FILES} per batch.")
    results, n_ok = [], 0
    single = len(files) == 1
    for f in files:
        data = await f.read()
        try:
            text = ingest.extract_bytes(f.filename or "berkas.txt", data)
            t = title.strip() if single and title.strip() else ingest.title_from_filename(f.filename or "berkas")
            r = _save(t, text, category, tags, owner, source or f.filename, gap if n_ok == 0 else None)
        except ingest.IngestError as e:
            r = {"status": "err", "message": str(e)}
        n_ok += r["status"] == "ok"
        results.append({"name": f.filename, **r})
    return {"results": results, "index": index.refresh() if n_ok else None}


@app.post("/documents/url")
def add_url(url: str = Body(...), title: str = Body(""), category: str = Body("Umum"), tags: str = Body(""),
            owner: str = Body(""), source: str = Body(""), gap: str | None = Body(None)):
    page_title, text = ingest.fetch_url(url.strip())
    r = _save(title.strip() or page_title, text, category, tags, owner, source or url.strip(), gap)
    if r["status"] == "ok":
        r["index"] = index.refresh()
    return r


@app.put("/documents/{doc_id}")
def edit_document(doc_id: str, fields: dict = Body(...), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    allowed = {k: v for k, v in fields.items() if k in ("title", "category", "tags", "owner", "source", "content")}
    d = store.update_document(doc_id, **allowed)
    index.refresh()
    return d


@app.post("/documents/{doc_id}/restore-version")
def restore_version(doc_id: str, version: int = Body(..., embed=True), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    d = store.restore_version(doc_id, version)
    index.refresh()
    return d


@app.post("/documents/bulk")
def bulk(action: str = Body(...), ids: list[str] = Body(...), value: str = Body(""),
         x_admin_token: str | None = Header(None)):
    if action != "review":
        require_admin(x_admin_token)
    fn = {"delete": lambda: store.soft_delete(ids), "restore": lambda: store.restore(ids),
          "purge": lambda: store.purge(ids), "category": lambda: store.set_category(ids, value.strip()),
          "tag": lambda: store.add_tag(ids, value), "review": lambda: store.mark_reviewed(ids)}.get(action)
    if not fn:
        raise HTTPException(400, "Aksi tidak dikenal.")
    n = fn()
    if action != "review":
        index.refresh()
    return {"count": n}


# ------------------------------------------------------------------ index & backup
@app.get("/index")
def index_stats():
    return index.stats()


@app.post("/index/refresh")
def index_refresh(force: bool = Body(False, embed=True)):
    return index.refresh(force=force)


@app.get("/backup")
def backup(x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    data = json.dumps(store.export_backup(), ensure_ascii=False, indent=1).encode("utf-8")
    return Response(data, media_type="application/json",
                    headers={"Content-Disposition": f'attachment; filename="kb-backup-{store.now()[:10]}.json"'})


@app.post("/backup/import")
async def backup_import(file: UploadFile = File(...), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    try:
        data = json.loads((await file.read()).decode("utf-8-sig"))
        r = store.import_backup(data)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(400, f"Berkas backup tidak valid: {e}")
    index.refresh()
    return r


# ------------------------------------------------------------------ logs & gaps
@app.get("/logs")
def list_logs(text: str = "", status: str = "Semua", feedback: str = "Semua", fmt: str = "json-list"):
    feedback = {"Positif": "👍 Positif", "Negatif": "👎 Negatif"}.get(feedback, feedback)
    df = logs.filter_logs(logs.dataframe(), text, status, feedback)
    if fmt == "csv":
        return Response(logs.to_csv(df), media_type="text/csv",
                        headers={"Content-Disposition": 'attachment; filename="knowledge_log.csv"'})
    body = logs.to_json(df)
    if fmt == "json":
        return Response(body, media_type="application/json",
                        headers={"Content-Disposition": 'attachment; filename="knowledge_log.json"'})
    return Response(body, media_type="application/json")


@app.delete("/logs")
def clear_logs(x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    return {"count": store.clear_logs()}


@app.get("/gaps")
def gaps():
    return {"gaps": logs.unanswered(limit=200, include_closed=True), "statuses": store.GAP_STATUSES,
            "terms": logs.gap_terms()}


@app.put("/gaps")
def set_gap(key: str = Body(...), question: str = Body(...), status: str | None = Body(None),
            owner: str | None = Body(None), note: str | None = Body(None), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    return store.set_gap(key, question, status=status, owner=owner, note=note)


# ------------------------------------------------------------------ settings
@app.get("/settings")
def get_settings():
    cfg = config.load_config()
    import os
    return {"config": _cfg_public(),
            "providers": [{"key": p.key, "name": p.name, "models": p.models, "needs_key": p.needs_key,
                           "signup": p.signup, "env_key": p.env_key,
                           "env_set": bool(p.env_key and os.environ.get(p.env_key, "").strip()),
                           "configured": p.is_configured(cfg)} for p in providers.PROVIDERS.values()]}


@app.put("/settings")
def put_settings(body: dict = Body(...), x_admin_token: str | None = Header(None)):
    require_admin(x_admin_token)
    cfg = config.load_config()
    changes = {k: body[k] for k in ("provider", "model", "temperature", "top_k", "threshold", "review_months",
                                    "custom_base_url") if k in body}
    keys = dict(cfg["api_keys"])
    if body.get("api_key"):
        keys[body.get("provider", cfg["provider"])] = body["api_key"].strip()
    for k in body.get("remove_keys") or []:
        keys.pop(k, None)
    config.update_config(**changes, api_keys=keys)
    return _cfg_public()


@app.post("/settings/test")
def test_settings(provider: str = Body(...), model: str = Body(""), api_key: str = Body(""),
                  custom_base_url: str = Body(""), x_admin_token: str | None = Header(None)):
    if provider == "custom":  # base URL bebas → hanya admin (cegah SSRF)
        require_admin(x_admin_token)
    cfg = config.load_config()
    trial = {**cfg, "custom_base_url": custom_base_url or cfg["custom_base_url"],
             "api_keys": {**cfg["api_keys"], **({provider: api_key} if api_key else {})}}
    return providers.test_connection(provider, model, trial)


# ------------------------------------------------------------------ health
DEPS = [("fastapi", "fastapi"), ("scikit-learn", "sklearn"), ("rank-bm25", "rank_bm25"), ("pypdf", "pypdf"),
        ("python-docx", "docx"), ("beautifulsoup4", "bs4"), ("requests", "requests"), ("pandas", "pandas")]


@app.get("/health")
def health():
    cfg = config.load_config()
    rows = [{"name": "Python", "ok": sys.version_info >= (3, 11), "detail": f"{platform.python_version()} (butuh ≥ 3.11)"}]
    for dist, mod in DEPS:
        try:
            importlib.import_module(mod)
            rows.append({"name": f"Paket {dist}", "ok": True, "detail": md.version(dist)})
        except Exception as e:  # noqa: BLE001
            rows.append({"name": f"Paket {dist}", "ok": False, "detail": f"Tidak terpasang: {e}"})
    d = config.data_dir()
    try:
        probe = d / f".write-test-{uuid.uuid4().hex[:6]}"
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
        rows.append({"name": "Izin tulis folder data", "ok": True, "detail": str(d)})
    except OSError as e:
        rows.append({"name": "Izin tulis folder data", "ok": False, "detail": f"{d}: {e}"})
    s = store.stats()
    rows.append({"name": "Database SQLite", "ok": True, "detail": f"{s['documents']} dokumen, {s['queries']} log"})
    ist = index.stats()
    rows.append({"name": "Indeks pencarian", "ok": None if (not ist["built"] or ist["stale"]) else True,
                 "detail": "Belum dibangun" if not ist["built"] else
                 f"{ist['chunks']} chunk · {'perlu reindex' if ist['stale'] else 'sinkron'} · dibangun {str(ist['built_at'])[:16].replace('T', ' ')}"})
    p = providers.get(cfg["provider"])
    rows.append({"name": "Provider LLM", "ok": True if p.is_configured(cfg) else None,
                 "detail": f"{p.name} · {cfg['model']}" if p.is_configured(cfg) else
                 f"{p.name} belum dikonfigurasi, memakai mode ekstraktif"})
    return {"checks": rows}


@app.get("/health/evaluate")
def health_evaluate():
    cfg = config.load_config()
    index.ensure_fresh()
    return {"run": evaluate.run(cfg["threshold"], cfg["top_k"]), "sweep": evaluate.sweep(),
            "threshold": cfg["threshold"]}


@app.get("/_health")
def ping():
    return {"ok": True}
