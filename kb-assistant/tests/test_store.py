import json

import pytest

from core import config, store


def test_add_get_and_dedupe():
    d = store.add_document("SOP A", "Isi dokumen A tentang cuti.", category="HR", tags="cuti, SOP ,cuti", owner="HC")
    assert d["version"] == 1 and d["tags"] == ["cuti", "sop"]
    assert store.get_document(d["id"])["title"] == "SOP A"
    with pytest.raises(store.DuplicateError) as e:
        store.add_document("Judul lain", "Isi dokumen A tentang cuti.\n")
    assert "SOP A" in str(e.value)


def test_validation_limits():
    with pytest.raises(store.StoreError):
        store.add_document("x", "   ")
    with pytest.raises(store.StoreError):
        store.add_document("x", "a" * (config.MAX_DOC_CHARS + 1))
    d = store.add_document("", "Baris pertama jadi judul\nisi")
    assert d["title"] == "Baris pertama jadi judul"


def test_versioning_and_restore_version():
    d = store.add_document("Kebijakan", "Versi satu.")
    d2 = store.update_document(d["id"], content="Versi dua.")
    assert d2["version"] == 2
    vers = store.list_versions(d["id"])
    assert [v["version"] for v in vers] == [1] and vers[0]["content"] == "Versi satu."
    same = store.update_document(d["id"], content="Versi dua.")
    assert same["version"] == 2, "tanpa perubahan tidak membuat versi"
    d3 = store.restore_version(d["id"], 1)
    assert d3["version"] == 3 and d3["content"] == "Versi satu."


def test_soft_delete_trash_restore_purge():
    d = store.add_document("Hapus saya", "Konten untuk dihapus.")
    assert store.soft_delete(d["id"]) == 1
    assert store.list_documents() == []
    assert [x["id"] for x in store.list_documents(deleted=True)] == [d["id"]]
    with pytest.raises(store.DuplicateError) as e:
        store.add_document("lagi", "Konten untuk dihapus.")
    assert "Trash" in str(e.value)
    assert store.restore(d["id"]) == 1
    assert store.purge(d["id"]) == 0, "purge hanya untuk dokumen di Trash"
    store.soft_delete(d["id"])
    assert store.purge(d["id"]) == 1
    assert store.get_document(d["id"]) is None


def test_bulk_category_and_tag():
    a = store.add_document("A", "isi a")
    b = store.add_document("B", "isi b")
    assert store.set_category([a["id"], b["id"]], "Keuangan") == 2
    assert store.add_tag([a["id"]], "Penting") == 1
    assert store.get_document(a["id"])["tags"] == ["penting"]
    assert store.categories() == ["Keuangan"]


def test_sessions_messages_feedback_logs():
    s = store.create_session("Tes")
    m = store.add_message(s["id"], "assistant", "Jawab [S1]", citations=[{"label": "S1"}], confidence=0.4)
    store.set_feedback(m["id"], 1, "bagus")
    store.update_session(s["id"], pinned=True)
    assert store.list_sessions()[0]["pinned"] == 1
    store.add_log({"question": "q?", "message_id": m["id"], "answered": True, "confidence": 0.4})
    logs = store.list_logs()
    assert logs[0]["feedback"] == 1 and logs[0]["answered"] is True
    assert (config.data_dir() / "knowledge_log.jsonl").read_text(encoding="utf-8").count("\n") == 1
    assert store.clear_logs() == 1 and store.list_logs() == []
    store.delete_session(s["id"])
    assert store.list_messages(s["id"]) == []


def test_backup_roundtrip(tmp_path, monkeypatch):
    store.add_document("Doc 1", "Isi satu.", tags=["a"])
    d = store.add_document("Doc 2", "Isi dua.")
    store.update_document(d["id"], content="Isi dua revisi.")
    data = json.loads(json.dumps(store.export_backup()))
    monkeypatch.setenv("KB_DATA_DIR", str(tmp_path / "other"))
    res = store.import_backup(data)
    assert res["documents"] == 2
    assert len(store.list_versions(d["id"])) == 1
    assert store.import_backup(data)["skipped"] == 2
    with pytest.raises(store.StoreError):
        store.import_backup({"format": "lain"})


def test_atomic_config(tmp_data):
    cfg = config.load_config()
    assert cfg["admin_hash"] == config.hash_password("admin123")
    config.update_config(top_k=99)
    assert config.load_config()["top_k"] == 15
    config.update_config(threshold="x")
    assert config.load_config()["threshold"] == config.DEFAULTS["threshold"]
    assert not list(tmp_data.glob("*.tmp"))


def test_auth_verify_and_lockout():
    from core import auth
    ok, _ = auth.verify("admin123", client="t1")
    assert ok
    for _ in range(5):
        assert not auth.verify("salah", client="t2")[0]
    ok, msg = auth.verify("admin123", client="t2")
    assert not ok and "Terlalu banyak" in msg
    assert auth.change_password("admin123", "pendek")[0] is False
    assert auth.change_password("admin123", "rahasia-baru-1")[0] is True
    assert auth.verify("rahasia-baru-1", client="t3")[0]


def test_review_due_and_mark_reviewed():
    a = store.add_document("Lama", "Dokumen lama.")
    b = store.add_document("Baru", "Dokumen baru.")
    with store.conn() as c:
        c.execute("UPDATE documents SET updated_at='2024-01-01T00:00:00+00:00' WHERE id=?", (a["id"],))
    assert [d["id"] for d in store.review_due(12)] == [a["id"]]
    assert store.mark_reviewed(a["id"]) == 1
    assert store.review_due(12) == []
    assert store.get_document(a["id"])["version"] == 1, "tinjau tidak membuat versi baru"
    assert b["id"] not in [d["id"] for d in store.review_due(12)]


def test_gap_tracking_hides_closed():
    from core import logs

    for q in ["Kebijakan parkir motor?", "kebijakan parkir motor", "Aturan cuti haji?"]:
        store.add_log({"question": q, "answered": False})
    un = logs.unanswered(10)
    assert un[0]["count"] == 2 and un[0]["status"] == "Terbuka"
    store.set_gap(un[0]["key"], un[0]["question"], status="Ditugaskan", owner="Divisi Umum")
    un = logs.unanswered(10)
    assert un[0]["status"] == "Ditugaskan" and un[0]["owner"] == "Divisi Umum"
    store.set_gap(un[0]["key"], un[0]["question"], status="Selesai")
    assert len(logs.unanswered(10)) == 1 and len(logs.unanswered(10, include_closed=True)) == 2
    with pytest.raises(store.StoreError):
        store.set_gap("x", "x", status="Aneh")


def test_migration_adds_reviewed_at_to_old_db():
    import sqlite3

    p = store.db_path()
    with sqlite3.connect(p) as c:
        c.execute("DROP TABLE IF EXISTS documents")
        c.execute("CREATE TABLE documents (id TEXT PRIMARY KEY, title TEXT NOT NULL, content TEXT NOT NULL, category TEXT NOT NULL "
                  "DEFAULT 'Umum', tags TEXT NOT NULL DEFAULT '[]', owner TEXT NOT NULL DEFAULT '', source TEXT NOT NULL DEFAULT '', "
                  "sha256 TEXT NOT NULL, version INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL, updated_at TEXT NOT NULL, deleted_at TEXT)")
    d = store.add_document("Setelah migrasi", "isi")
    assert store.get_document(d["id"])["reviewed_at"] is None


def test_auth_global_bruteforce_cap(monkeypatch):
    from core import auth

    monkeypatch.setattr(auth, "_attempts", {})
    for i in range(auth.GLOBAL_MAX):
        assert not auth.verify("salah", client=f"penyerang-{i // 4}")[0]
    ok, msg = auth.verify("admin123", client="sesi-baru-lain")
    assert not ok and "Terlalu banyak" in msg, "batas global harus menahan brute-force dari banyak sesi"


def test_import_rejects_malformed_backup_atomically():
    bad = [
        {"format": "kb-assistant-backup", "documents": "x"},
        {"format": "kb-assistant-backup", "documents": ["abc"]},
        {"format": "kb-assistant-backup", "documents": [{"id": "1", "title": "t"}]},
        {"format": "kb-assistant-backup", "documents": [{"id": "1", "title": "t", "content": "c", "created_at": 1, "updated_at": 2}]},
        {"format": "kb-assistant-backup", "documents": [], "messages": [{"id": "m"}]},
    ]
    for b in bad:
        with pytest.raises(store.StoreError):
            store.import_backup(b)
    assert store.stats()["documents"] == 0 and store.list_sessions() == []
    ok = {"format": "kb-assistant-backup", "documents": [
        {"id": "1", "title": "Judul", "content": "Isi dokumen", "created_at": "2025-01-01T00:00:00+00:00",
         "updated_at": "2025-01-01T00:00:00+00:00", "tags": 5, "version": "x", "sha256": "palsu"}]}
    assert store.import_backup(ok)["documents"] == 1
    d = store.get_document("1")
    assert d["tags"] == [] and d["version"] == 1 and d["sha256"] == store.sha256_text("Isi dokumen")
