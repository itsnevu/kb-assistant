"""Smoke test end-to-end headless: ingest → index → retrieve → answer → log → ekspor.

Berjalan tanpa API key dan tanpa internet:
- URL di-ingest dari server HTTP lokal sementara.
- Jalur LLM streaming diuji terhadap server OpenAI-compatible tiruan (lokal) lewat provider "custom".
Data ditulis ke folder sementara sehingga data asli tidak tersentuh.
"""
from __future__ import annotations

import io
import json
import os
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TMP = tempfile.mkdtemp(prefix="kb-smoke-")
os.environ["KB_DATA_DIR"] = TMP
for k in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "CEREBRAS_API_KEY", "CUSTOM_API_KEY", "CUSTOM_BASE_URL"):
    os.environ.pop(k, None)

from core import answer, config, index, ingest, logs, retrieve, store  # noqa: E402
from scripts import seed  # noqa: E402

PAGE = """<html><head><title>Kebijakan Parkir Kantor</title></head><body><nav>menu</nav><main>
<h1>Kebijakan Parkir</h1><p>Parkir motor karyawan gratis di basement B1.</p>
<p>Parkir mobil dikenakan Rp5.000 per hari; kartu langganan Rp150.000 per bulan diajukan ke bagian umum ekstensi 1200.</p>
</main><script>track()</script></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # senyap
        return None

    def do_GET(self):
        body = PAGE.encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):  # server OpenAI-compatible tiruan (SSE)
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n))
        assert req["stream"] is True and req["messages"][0]["role"] == "system"
        assert "KONTEKS" in req["messages"][-1]["content"]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for tok in ["Parkir mobil ", "dikenakan ", "Rp5.000 per hari ", "[S1]."]:
            self.wfile.write(f"data: {json.dumps({'choices': [{'delta': {'content': tok}}]})}\n\n".encode())
            self.wfile.flush()
            time.sleep(0.01)
        self.wfile.write(b"data: [DONE]\n\n")


def check(cond: bool, msg: str) -> None:
    print(("  OK   " if cond else "  GAGAL ") + msg)
    if not cond:
        raise SystemExit(1)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{srv.server_port}"
    print(f"Folder data sementara: {TMP}")

    print("1. CAPTURE")
    for d in seed.DOCS:
        store.add_document(**d)
    check(store.stats()["documents"] == 12, "12 dokumen seed tersimpan")
    import docx

    buf = io.BytesIO()
    doc = docx.Document()
    doc.add_paragraph("Kebijakan dress code: Senin-Kamis kemeja berkerah, Jumat batik atau kaos berkerah.")
    doc.save(buf)
    text = ingest.extract_bytes("kebijakan_dress_code.docx", buf.getvalue())
    d = store.add_document(ingest.title_from_filename("kebijakan_dress_code.docx"), text, category="HR", tags="dress code")
    check(d["title"] == "Kebijakan dress code", f"DOCX di-ingest, judul otomatis: {d['title']}")
    csv_text = ingest.extract_bytes("plafon.csv", "level,plafon_hotel\nStaf,800000\nManajer,1200000\n".encode())
    store.add_document("Plafon hotel", csv_text, category="Keuangan")
    title, page_text = ingest.fetch_url(base + "/parkir", allow_private=True)
    check("track()" not in page_text and "menu" not in page_text, "HTML dibersihkan (script/nav dibuang)")
    store.add_document(title, page_text, category="Umum", source=base + "/parkir")
    check(title == "Kebijakan Parkir Kantor", "URL di-ingest dengan judul halaman")
    try:
        store.add_document("dup", text)
        check(False, "dedupe SHA-256")
    except store.DuplicateError as e:
        check("Duplikat" in str(e), f"dedupe SHA-256: {e}")

    print("2. STORAGE")
    v2 = store.update_document(d["id"], content=text + " Sepatu tertutup wajib di area kantor.")
    check(v2["version"] == 2 and len(store.list_versions(d["id"])) == 1, "edit menyimpan versi lama (v1) → v2")
    store.soft_delete(d["id"])
    check(store.stats()["trash"] == 1, "soft delete → Trash")
    store.restore(d["id"])
    check(store.stats()["trash"] == 0, "restore dari Trash")

    print("3. INDEX")
    check(index.is_stale(), "indeks terdeteksi stale sebelum dibangun")
    r = index.refresh()
    check(r["chunks"] >= 15 and not index.is_stale(), f"indeks dibangun: {r['documents']} dok, {r['chunks']} chunk, {r['seconds']} dtk")
    r2 = index.refresh()
    check(r2["rechunked"] == 0, "refresh inkremental: 0 dokumen di-chunk ulang bila tidak ada perubahan")

    print("4. RETRIEVE")
    res = retrieve.search("berapa tarif parkir mobil per hari", top_k=5, threshold=0.14)
    check(res["hits"][0].title == "Kebijakan Parkir Kantor" and res["answerable"], f"hit teratas benar (keyakinan {res['confidence']:.3f})")
    res = retrieve.search("berapa tarif parkir", top_k=5, filters={"categories": ["HR"]})
    check(all(h.category == "HR" for h in res["hits"]), "filter kategori dihormati")

    print("5. ANSWER (tanpa API key → ekstraktif)")
    cfg = config.load_config()
    s = store.create_session("Smoke")
    out = answer.ask("Berapa tarif parkir mobil per hari?", s["id"], cfg)
    check(out["prep"]["mode"] == "extractive" and "Rp5.000" in out["prep"]["text"], "jawaban ekstraktif memuat angka sumber")
    check(out["message"]["citations"][0]["label"] == "S1", "sitasi [S1] tersimpan di pesan")
    out = answer.ask("Siapa pemenang piala dunia 2022?", s["id"], cfg)
    check(out["prep"]["mode"] == "not_found" and answer.NOT_FOUND in out["prep"]["text"], "pertanyaan di luar KB ditolak dengan sopan")

    print("6. ANSWER (LLM streaming via server OpenAI-compatible lokal)")
    cfg_llm = {**cfg, "provider": "custom", "model": "mock", "custom_base_url": base + "/v1"}
    prep = answer.prepare("Berapa tarif parkir mobil?", [], cfg_llm)
    toks = list(answer.stream_answer(prep, [], cfg_llm))
    check(len(toks) >= 4, f"streaming token: {len(toks)} potongan")
    check(prep["mode"] == "llm" and "Sumber: [S1]" in prep["text"], "jawaban LLM bersitasi + baris Sumber")
    answer.finalize(prep, s["id"], [])
    cfg_bad = {**cfg, "provider": "custom", "model": "mock", "custom_base_url": "http://127.0.0.1:9/v1"}
    prep = answer.prepare("Berapa tarif parkir mobil?", [], cfg_bad)
    txt = "".join(answer.stream_answer(prep, [], cfg_bad))
    check(prep["mode"] == "extractive" and "Tidak bisa terhubung" in txt, "provider gagal → fallback ekstraktif + pesan Indonesia")

    print("7. LOG & FEEDBACK")
    store.set_feedback(out["message"]["id"], 0, "belum ada di KB")
    lg = store.list_logs()
    check(len(lg) == 3 and sum(not x["answered"] for x in lg) == 1, f"{len(lg)} kueri tercatat, 1 tak terjawab")
    check(logs.unanswered()[0]["question"].startswith("Siapa pemenang"), "analisis tak terjawab")
    check(any(x["feedback"] == 0 for x in lg), "feedback tersimpan & tergabung ke log")

    print("8. EKSPOR")
    df = logs.dataframe()
    csv_b, json_b = logs.to_csv(df), logs.to_json(df)
    check(b"question" in csv_b and len(json.loads(json_b)) == 3, f"ekspor CSV ({len(csv_b)} B) & JSON ({len(json_b)} B)")
    bk = store.export_backup()
    out_path = Path(TMP) / "backup.json"
    config.atomic_write_text(out_path, json.dumps(bk, ensure_ascii=False))
    check(len(bk["documents"]) == 15 and out_path.stat().st_size > 10_000, f"backup JSON {out_path.stat().st_size:,} B")
    os.environ["KB_DATA_DIR"] = TMP + "-restore"
    imp = store.import_backup(json.loads(out_path.read_text(encoding="utf-8")))
    check(imp["documents"] == 15 and imp["logs"] == 3, "impor backup ke folder baru")

    srv.shutdown()
    print("\nSMOKE TEST LULUS ✅")


if __name__ == "__main__":
    main()
