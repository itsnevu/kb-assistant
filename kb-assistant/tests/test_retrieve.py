import pytest

from core import answer, config, index, retrieve, store
from scripts import seed


def _seed():
    for d in seed.DOCS:
        store.add_document(**d)
    index.refresh()


def test_hybrid_ranks_correct_document():
    _seed()
    cases = {
        "berapa hari cuti tahunan karyawan tetap": "Kebijakan Cuti Karyawan 2025",
        "batas nilai pengadaan tender terbatas": "SOP Pengadaan Barang dan Jasa",
        "kata sandi minimal berapa karakter": "Kebijakan Keamanan Data dan Pelindungan Data Pribadi",
        "uang harian manajer perjalanan dinas": "Kebijakan Perjalanan Dinas dan Reimbursement",
        "laptop hilang": "SOP Pengelolaan Aset TI dan Perangkat",
        "upah lembur hari libur": "Ketentuan Lembur dan Kompensasi",
    }
    for q, title in cases.items():
        r = retrieve.search(q, top_k=5, threshold=0.14)
        assert r["hits"][0].title == title, q
        assert r["answerable"], q
        assert set(r["hits"][0].parts) == {"tfidf_word", "tfidf_char", "bm25"}


def test_threshold_rejects_out_of_domain():
    _seed()
    for q in ["resep rendang padang", "harga saham bitcoin hari ini", "jadwal liga inggris malam ini"]:
        r = retrieve.search(q, top_k=5, threshold=0.14)
        assert not r["answerable"], (q, r["confidence"])


def test_synonym_expansion():
    exp = retrieve.expand_query("hak karyawan")
    assert "pegawai" in exp and "staf" in exp
    _seed()
    r = retrieve.search("pembelian dari pemasok", top_k=3)
    assert r["hits"][0].title == "SOP Pengadaan Barang dan Jasa"


def test_filters_category_tag_date():
    _seed()
    r = retrieve.search("prosedur", top_k=10, filters={"categories": ["HR"]})
    assert r["hits"] and all(h.category == "HR" for h in r["hits"])
    r = retrieve.search("penanganan", top_k=10, filters={"tags": ["insiden"]})
    assert {h.title for h in r["hits"]} == {"SOP Penanganan Insiden Keamanan Informasi"}
    r = retrieve.search("cuti", top_k=5, filters={"date_to": "2000-01-01"})
    assert r["hits"] == []


def test_mmr_removes_near_duplicates_and_respects_top_k():
    base = "Prosedur pengembalian laptop saat resign wajib dilakukan pada hari kerja terakhir. "
    store.add_document("Dup 1", base * 3)
    store.add_document("Dup 2", base * 3 + "Tambahan.")
    store.add_document("Lain", "Kebijakan parkir mobil Rp5.000 per hari.")
    index.refresh()
    r = retrieve.search("pengembalian laptop resign", top_k=3)
    titles = [h.title for h in r["hits"]]
    assert len(titles) <= 3
    assert not ({"Dup 1", "Dup 2"} <= set(titles)), "MMR harus membuang duplikat hampir identik"
    assert [h.label for h in r["hits"]] == [f"S{i}" for i in range(1, len(titles) + 1)]


def test_index_stale_detection_and_incremental():
    _seed()
    assert not index.is_stale()
    d = store.list_documents()[0]
    store.update_document(d["id"], content=d["content"] + "\nTambahan aturan baru.")
    assert index.is_stale()
    r = index.refresh()
    assert r["rechunked"] == 1 and not index.is_stale()
    store.soft_delete(d["id"])
    assert index.is_stale()
    assert index.refresh()["removed"] == 1


def test_answer_extractive_without_key_and_not_found():
    _seed()
    cfg = config.load_config()
    s = store.create_session()
    r = answer.ask("Berapa hari cuti tahunan karyawan tetap?", s["id"], cfg)
    p = r["prep"]
    assert p["mode"] == "extractive" and "14 hari kerja" in p["text"] and "Sumber:" in p["text"]
    assert r["message"]["citations"] and r["message"]["citations"][0]["label"] == "S1"
    assert len(p["followups"]) == 3
    r2 = answer.ask("Resep rendang padang?", s["id"], cfg)
    assert r2["prep"]["mode"] == "not_found" and answer.NOT_FOUND in r2["prep"]["text"]
    logs = store.list_logs()
    assert len(logs) == 2 and sum(l["answered"] for l in logs) == 1


def test_followup_rewrite_uses_history():
    hist = [{"role": "user", "content": "Berapa uang harian perjalanan dinas?"}, {"role": "assistant", "content": "..."}]
    rq = answer.rewrite_query("kalau direktur?", hist)
    assert "jalan" in rq and "hari" in rq  # token sudah di-stem (perjalanan→jalan, harian→hari)
    assert answer.rewrite_query("Berapa batas nilai pengadaan langsung tanpa tender?", hist).startswith("Berapa batas")


def test_context_budget_drops_lowest():
    hits = [retrieve.Hit(f"c{i}", "d", f"T{i}", "HR", [], "x" * 2500, score=1 - i * 0.1, label=f"S{i + 1}") for i in range(4)]
    ctx, used = answer.build_context(hits, budget=6000)
    assert len(ctx) <= 6000
    assert [h.label for h in used] == ["S1", "S2"]


def test_provider_errors_fall_back_to_extractive(monkeypatch):
    from core import providers

    _seed()
    cfg = {**config.load_config(), "provider": "groq", "api_keys": {"groq": "kunci-palsu"}}

    def boom(*a, **k):
        raise providers.ProviderError("Kuota/limit Groq habis.", "quota")
        yield  # pragma: no cover

    monkeypatch.setattr(providers.Provider, "complete", boom)
    prep = answer.prepare("Berapa hari cuti tahunan?", [], cfg)
    text = "".join(answer.stream_answer(prep, [], cfg))
    assert prep["mode"] == "extractive" and "Kuota" in text and "Mode ekstraktif" in text


def test_llm_stream_appends_sources(monkeypatch):
    from core import providers

    _seed()
    cfg = {**config.load_config(), "provider": "groq", "api_keys": {"groq": "kunci"}}
    monkeypatch.setattr(providers.Provider, "complete", lambda self, *a, **k: iter(["Cuti tahunan ", "14 hari kerja [S1]."]))
    prep = answer.prepare("Berapa hari cuti tahunan?", [], cfg)
    chunks = list(answer.stream_answer(prep, [], cfg))
    assert len(chunks) >= 2, "harus streaming per token"
    assert prep["mode"] == "llm" and "Sumber: [S1]" in prep["text"]


def test_light_stemmer():
    from core.index import stem

    assert stem("dibawa") == stem("bawa") == "bawa"
    assert stem("dilaporkan") == "lapor"
    assert stem("pengadaan") == stem("pengadaan")  # deterministik
    assert stem("14") == "14" and stem("cuti") == "cuti"


def test_evaluation_metrics_on_seed():
    from core import evaluate

    _seed()
    r = evaluate.run(threshold=0.14)
    assert r["n_in"] == 27 and r["n_out"] == 8
    assert r["hit1"] >= 0.9 and r["mrr"] >= 0.9
    assert r["reject_rate"] == 1.0 and r["recall_threshold"] >= 0.95


def test_save_answer_as_faq_closes_loop():
    _seed()
    cfg = config.load_config()
    s = store.create_session()
    r = answer.ask("Berapa tunjangan internet untuk WFH?", s["id"], cfg)
    doc = answer.save_as_faq("Berapa tunjangan internet untuk WFH?", r["message"])
    assert doc["category"] == "FAQ" and doc["title"].startswith("FAQ: Berapa tunjangan internet")
    assert "Rp300.000" in doc["content"] and "Dokumen rujukan:" in doc["content"]
    assert not index.is_stale()
    with pytest.raises(store.DuplicateError):
        answer.save_as_faq("Berapa tunjangan internet untuk WFH?", r["message"])
    nf = answer.ask("Resep rendang padang?", s["id"], cfg)
    with pytest.raises(store.StoreError, match="Hanya jawaban"):
        answer.save_as_faq("Resep rendang padang?", nf["message"])


def test_evaluation_counts_faq_as_its_source():
    from core import evaluate

    _seed()
    s = store.create_session()
    r = answer.ask("Berapa tunjangan internet untuk WFH?", s["id"], config.load_config())
    answer.save_as_faq("Berapa tunjangan internet untuk WFH?", r["message"])
    assert evaluate.run(threshold=0.14)["hit1"] == 1.0


def test_nasal_stemming_consistent():
    from core.index import stem

    assert stem("meminjam") == stem("dipinjam") == "pinjam"
    assert stem("menyimpan") == stem("disimpan")
    assert stem("pengajuan") == stem("diajukan") == stem("mengajukan")
    assert stem("menulis") == "tulis"


def test_standalone_question_not_polluted_by_history():
    _seed()
    store.add_document("Peminjaman payung", "Payung kantor dapat dipinjam di resepsionis lantai 1.")
    index.refresh()
    cfg = config.load_config()
    hist = [{"role": "user", "content": "Di mana meminjam payung kantor?"}, {"role": "assistant", "content": "..."}]
    p = answer.prepare("Berapa hari cuti tahunan?", hist, cfg)
    assert p["answerable"] and p["hits"][0].title == "Kebijakan Cuti Karyawan 2025"
    p2 = answer.prepare("kalau karyawan kontrak?", [{"role": "user", "content": "Berapa hari cuti tahunan karyawan tetap?"}], cfg)
    assert p2["answerable"] and p2["hits"][0].title == "Kebijakan Cuti Karyawan 2025"
