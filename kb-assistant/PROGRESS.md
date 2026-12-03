# PROGRESS

## Fase
- [x] Fase 1 — Scaffold, git init, PROGRESS.md
- [x] Fase 2 — Core (config, store, ingest, chunker, index, retrieve)
- [x] Fase 3 — Lapisan AI (providers, answer, logs, auth)
- [x] Fase 4 — UI (theme, app, 7 halaman)
- [x] Fase 5 — Seed, tes, smoke test, Dockerfile
- [x] Fase 6 — Dokumentasi & deploy
- [x] Fase 7 — QA penuh (lihat docs/QA_REPORT.md)

## Fitur (acceptance criteria) — bukti di docs/QA_REPORT.md §4
- [x] F1 State kosong dengan penjelasan + CTA "Tambah dokumen pertama"
- [x] F2 Capture: multi-berkas pdf/docx/txt/md/csv/json, tempel teks, URL, metadata, judul otomatis, dedupe SHA-256
- [x] F3 Storage: versi saat edit, soft delete, Trash + restore, hapus permanen
- [x] F4 Index: chunk 700/140 + metadata, inkremental, tombol reindex, statistik, peringatan stale
- [x] F5 Retrieval: hybrid TF-IDF word+char + BM25, cosine, MMR, filter kategori/tag/tanggal, top-k, ambang, sinonim
- [x] F6 Answering: prompt RAG ketat, streaming, chip [S1] klik, badge keyakinan, "belum ada di KB" + saran, 3 lanjutan
- [x] F7 Chat: multi-turn per sesi, sesi baru, pin, regenerate, salin, feedback 👍/👎 tersimpan
- [x] F8 Source viewer: panel samping, snippet disorot, metadata, tombol buka dokumen
- [x] F9 Log: semua pencarian + feedback, filter, ekspor CSV/JSON, analisis tak terjawab
- [x] F10 Admin: password SHA-256, CRUD, aksi massal, backup/impor JSON, reindex, bersihkan log
- [x] F11 Settings: provider, model, temperature, top-k, threshold, tema, Test koneksi nyata, simpan lokal
- [x] F12 Dashboard: jumlah dokumen/chunk/kueri, distribusi kategori, 5 tak terjawab, grafik cakupan
- [x] F13 Seed: 12 dokumen Indonesia berisi angka & prosedur konkret
- [x] F14 Health: versi Python, dependensi, izin tulis, status indeks, status provider

## Iterasi 2 — peningkatan
- [x] Pengingat tinjauan dokumen usang (tab Tinjauan, chip di kartu, kartu Dashboard, periode di Settings)
- [x] Simpan jawaban sebagai FAQ (Sharing → Capture)
- [x] Celah pengetahuan bertugas: PIC + status, tertutup otomatis saat dokumen ditambahkan
- [x] Stemmer Indonesia ringan (Hit@1 96,3% → 100%)
- [x] Evaluasi retrieval terukur: `core/evaluate.py`, `scripts/evaluate.py`, halaman Health

## Definition of Done
- [x] Semua F1–F14 lulus dan tercentang
- [x] `pytest -q` hijau (51 passed), smoke test lulus, health endpoint 200
- [x] Tidak ada TODO/stub/`pass`/tombol mati (grep bersih; 26/26 langkah UI + 14/14 uji eksploratif + uji tambahan)
- [x] Berguna penuh tanpa API key (mode ekstraktif); dengan key: jawaban bersitasi & streaming (diuji via server OpenAI-compatible)
- [x] Tema gelap dan terang rapi (screenshots 01/13, 02/14, 09/15, 06/16)
- [x] Deliverable non-kode lengkap: README, DOKUMENTASI, ARSITEKTUR, SKRIP_VIDEO, DEPLOY, DECISIONS, QA_REPORT, Dockerfile, .env.example
- [x] `.env` dan `data/` tidak masuk git
- [x] QA_REPORT berisi hasil uji nyata
- [x] Commit terakhir bersih, `git status` tanpa sisa
