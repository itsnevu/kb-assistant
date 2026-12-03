# 📚 KB Assistant — Knowledge Retrieval Assistant

Aplikasi web berbasis AI untuk **menemukan kembali pengetahuan internal organisasi**. Pengguna mengunggah dokumen
(SOP, kebijakan, notulen, halaman web), lalu bertanya dalam bahasa alami. Asisten menjawab **hanya dari dokumen
tersebut** dengan **sitasi yang bisa diklik**, dan setiap pencarian tercatat sebagai **knowledge log** untuk
menemukan celah pengetahuan.

> Final project mata kuliah Knowledge Management — proses KMS yang didukung: **Knowledge Retrieval**.
> Fungsi AI: **RAG (Retrieval-Augmented Generation)** dengan LLM gratis (OpenAI-compatible) + fallback ekstraktif.
> Aplikasi **100% berfungsi tanpa API key**; key hanya meningkatkan kualitas jawaban.

![Chat dengan sitasi dan panel sumber](docs/screenshots/03-source-panel.png)

## Pemetaan 4 komponen Knowledge Management

| Komponen KM | Fitur yang diimplementasikan | File utama |
|---|---|---|
| **Knowledge Capture** | Unggah multi-berkas (PDF/DOCX/TXT/MD/CSV/JSON, drag-drop), tempel teks, impor URL (fetch + bersihkan HTML), form metadata (judul, kategori, tag, pemilik, sumber), judul otomatis dari nama berkas, deduplikasi SHA-256 | [`core/ingest.py`](core/ingest.py), [`views/capture.py`](views/capture.py) |
| **Knowledge Storage** | SQLite (WAL) + jejak audit JSONL, versi dokumen tiap edit, soft delete → Trash → restore / hapus permanen, backup & impor JSON, tulis atomik, **pengingat tinjauan** dokumen usang (> 12 bulan) | [`core/store.py`](core/store.py), [`core/config.py`](core/config.py), [`views/library.py`](views/library.py) |
| **Knowledge Retrieval** | Chunking 700/140, indeks inkremental + deteksi stale, hybrid TF-IDF (word 1–2 gram + char 3–5 gram) + BM25, cosine similarity, MMR, filter kategori/tag/tanggal, top-k, ambang keyakinan, ekspansi sinonim, stemmer Indonesia ringan, **evaluasi terukur** (Hit@1 100%, MRR 1,00 pada 27+8 pertanyaan uji) | [`core/chunker.py`](core/chunker.py), [`core/index.py`](core/index.py), [`core/retrieve.py`](core/retrieve.py) |
| **Knowledge Sharing** | Jawaban RAG bersitasi `[S1]`, panel sumber dengan sorotan, badge keyakinan, 3 pertanyaan lanjutan, knowledge log + feedback 👍/👎, ekspor CSV/JSON, analisis pertanyaan tak terjawab, **celah pengetahuan bertugas** (PIC + status, tertutup otomatis saat dokumen ditambahkan), **Jadikan jawaban FAQ** | [`core/answer.py`](core/answer.py), [`core/logs.py`](core/logs.py), [`core/evaluate.py`](core/evaluate.py), [`views/chat.py`](views/chat.py), [`views/logs.py`](views/logs.py) |

Lapisan AI: [`core/providers.py`](core/providers.py) — Groq, Google Gemini, OpenRouter, Cerebras, Ollama (lokal), Custom.

## Menjalankan secara lokal

Butuh Python 3.11+.

```bash
cd kb-assistant
python -m venv .venv && . .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/seed.py                             # 12 dokumen contoh (opsional)
streamlit run app.py                               # buka http://localhost:8501
```

Opsional — aktifkan LLM: salin `.env.example` ke `.env` / set environment variable (mis. `GROQ_API_KEY`), **atau**
masuk admin → **Settings** → tempel API key → **Test koneksi** → **Simpan**. Tanpa key, jawaban memakai mode
ekstraktif (2 potongan paling relevan + skornya).

Docker:

```bash
docker build -t kb-assistant . && docker run -p 8501:8501 -e GROQ_API_KEY=... kb-assistant
```

## Akun demo

| Peran | Kredensial | Akses |
|---|---|---|
| Pengguna | — (tanpa login) | Dashboard, Chat, Capture, Library (baca), Log (baca/ekspor), Health |
| Admin | password **`admin123`** | + edit dokumen (berversi), Trash/restore/hapus permanen, aksi massal, backup/impor, bersihkan log, simpan Settings |

Password disimpan sebagai hash SHA-256 di `data/config.json`; ganti di **Settings → Ganti password admin**
(atau set `KB_ADMIN_PASSWORD` sebelum start pertama).

## Verifikasi

```bash
python -m compileall .
pytest -q                          # 51 tes unit
python scripts/evaluate.py         # metrik retrieval: Hit@1, Hit@3, MRR, sapuan ambang
python scripts/seed.py
python scripts/smoke_test.py       # ingest → index → retrieve → answer → log → ekspor (tanpa key/internet)
streamlit run app.py --server.headless true &
curl -sf http://localhost:8501/_stcore/health
python scripts/ui_check.py         # opsional: 26 langkah uji UI (pip install playwright && playwright install chromium)
python scripts/ui_explore.py       # opsional: 14 skenario eksploratif (berkas rusak, XSS, HP, dll.)
python scripts/ui_llm_check.py     # opsional: uji streaming LLM di UI via server OpenAI-compatible tiruan
```

Hasil uji nyata: [`docs/QA_REPORT.md`](docs/QA_REPORT.md).

## Struktur

```
app.py            entry, routing (st.navigation), sidebar 280px
theme.py          design system: token warna gelap/terang, Inter, komponen HTML, grafik & tabel bertema
core/             config · store · ingest · chunker · index · retrieve · providers · answer · logs · auth · evaluate
views/            dashboard · chat · capture · library · logs · settings · health
scripts/          seed.py · smoke_test.py · evaluate.py · ui_check.py · ui_explore.py · ui_llm_check.py
tests/            test_chunker · test_retrieve · test_store · test_ingest · test_ui_helpers
docs/             ARSITEKTUR · DOKUMENTASI · SKRIP_VIDEO · DEPLOY · DECISIONS · QA_REPORT · screenshots/
data/             (lokal, tidak masuk git) kb.sqlite3 · index.pkl · knowledge_log.jsonl · config.json
```

Dokumentasi lengkap: [`docs/DOKUMENTASI.md`](docs/DOKUMENTASI.md) · Arsitektur: [`docs/ARSITEKTUR.md`](docs/ARSITEKTUR.md) ·
Deploy: [`docs/DEPLOY.md`](docs/DEPLOY.md) · Skrip video: [`docs/SKRIP_VIDEO.md`](docs/SKRIP_VIDEO.md)
