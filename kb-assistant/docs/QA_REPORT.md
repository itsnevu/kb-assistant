# QA Report

**Tanggal uji:** 26 November 2026 · **Lingkungan:** Windows 11, Python 3.12.10, Streamlit 1.67.0, scikit-learn 1.9.1,
Chromium (Playwright) · **Kondisi:** tanpa API key apa pun (env bersih), folder `data/` dikosongkan sebelum uji.

Semua hasil di bawah adalah keluaran nyata perintah yang dijalankan, bukan klaim. Tangkapan layar ada di
[`screenshots/`](screenshots/).

## 1. Pipeline verifikasi (bagian 9 spesifikasi)

```
$ python -m compileall -q .
exit 0
$ pytest -q
......................................                                   [100%]
45 passed in 8.27s
$ python scripts/seed.py
Seed selesai: 12 dokumen ditambahkan, 0 dilewati (duplikat).
Indeks: 12 dokumen, 37 chunk, 0.161 detik.
$ python scripts/seed.py  (ulang, idempoten)
Seed selesai: 0 dokumen ditambahkan, 12 dilewati (duplikat).
Indeks: 12 dokumen, 37 chunk, 0.046 detik.
$ python scripts/smoke_test.py
1. CAPTURE
  OK   12 dokumen seed tersimpan
  OK   DOCX di-ingest, judul otomatis: Kebijakan dress code
  OK   HTML dibersihkan (script/nav dibuang)
  OK   URL di-ingest dengan judul halaman
  OK   dedupe SHA-256: Duplikat: isi identik dengan dokumen "Kebijakan dress code".
2. STORAGE
  OK   edit menyimpan versi lama (v1) → v2
  OK   soft delete → Trash
  OK   restore dari Trash
3. INDEX
  OK   indeks terdeteksi stale sebelum dibangun
  OK   indeks dibangun: 15 dok, 40 chunk, 0.102 dtk
  OK   refresh inkremental: 0 dokumen di-chunk ulang bila tidak ada perubahan
4. RETRIEVE
  OK   hit teratas benar (keyakinan 0.400)
  OK   filter kategori dihormati
5. ANSWER (tanpa API key → ekstraktif)
  OK   jawaban ekstraktif memuat angka sumber
  OK   sitasi [S1] tersimpan di pesan
  OK   pertanyaan di luar KB ditolak dengan sopan
6. ANSWER (LLM streaming via server OpenAI-compatible lokal)
  OK   streaming token: 5 potongan
  OK   jawaban LLM bersitasi + baris Sumber
  OK   provider gagal → fallback ekstraktif + pesan Indonesia
7. LOG & FEEDBACK
  OK   3 kueri tercatat, 1 tak terjawab
  OK   analisis tak terjawab
  OK   feedback tersimpan & tergabung ke log
8. EKSPOR
  OK   ekspor CSV (738 B) & JSON (1489 B)
  OK   backup JSON 34,365 B
  OK   impor backup ke folder baru
SMOKE TEST LULUS ✅
$ streamlit run app.py --server.headless true &
$ curl -sf http://localhost:8501/_stcore/health
ok  [HTTP 200]
GET / -> HTTP 200          GET /chat -> HTTP 200      GET /capture -> HTTP 200
GET /library -> HTTP 200   GET /log -> HTTP 200       GET /settings -> HTTP 200
GET /health -> HTTP 200
```

Rincian 45 tes unit (iterasi 2): `test_chunker` (7), `test_store` (9: CRUD, dedupe, versi, Trash/purge, aksi massal, sesi/feedback/log,
backup, config atomik, auth + lockout), `test_ingest` (9: txt/md/csv/json/docx/pdf, penolakan format/ukuran, pembersihan HTML,
blokir SSRF), `test_retrieve` (11: ranking hybrid, ambang luar domain, sinonim, filter, MMR, stale/inkremental, jawaban
ekstraktif & not-found, rewrite multi-turn, budget konteks, fallback error provider, streaming LLM + baris Sumber),
`test_ui_helpers` (2: escape HTML/JS anti-XSS).

## 2. Uji UI end-to-end (Playwright, `scripts/ui_check.py`)

Server dijalankan dengan data seed, browser Chromium headless 1440×900.

```
PASS  Dashboard tampil
PASS  Chat: tanya & jawab bersitasi                          jawaban + badge keyakinan muncul
PASS  Chat: klik chip sitasi → panel sumber                  panel sumber terbuka
PASS  Chat: feedback 👍                                       feedback diklik
PASS  Chat: pertanyaan di luar KB                            pesan tidak ditemukan + saran
PASS  Chat: regenerate, pin, sesi baru, pertanyaan lanjutan  regenerate, pin, sesi baru, contoh & lanjutan
PASS  Capture: tempel teks                                   teks tersimpan
PASS  Capture: dedupe SHA-256                                pesan duplikat
PASS  Capture: unggah multi-berkas                           2 berkas (txt+csv) tersimpan, judul otomatis
PASS  Library: kartu dokumen
PASS  Library: login admin + backup                          login admin OK
PASS  Library: edit berversi, Trash, restore                 edit → versi 2, dialog konfirmasi → Trash → pulihkan
PASS  Library: reindex                                       reindex
PASS  Log tampil + ekspor
PASS  Log: analisis tak terjawab
PASS  Settings tampil
PASS  Settings: test koneksi tanpa key                       test koneksi memberi pesan nyata
PASS  Health tampil
PASS  Tema terang                                            latar rgb(248, 250, 252)
PASS  Chat tema terang
PASS  Log tema terang (persisten)                            tema bertahan setelah navigasi & reload (log?theme=light)
PASS  Library tabel tema terang                              tabel + aksi massal
22/22 langkah lulus   (iterasi 1; iterasi 2: 26/26, lihat §7)
```

Uji tambahan (Playwright):

```
PASS  F1 state kosong: penjelasan + CTA tampil                         (server kedua, folder data kosong)
PASS  F1 CTA 'Tambah dokumen pertama' → halaman Capture
PASS  F1 Chat kosong menampilkan state kosong
PASS  F13 tombol 'Muat 12 dokumen contoh' mengisi KB dari state kosong
PASS  Salin jawaban → clipboard        label "✅ Tersalin", isi clipboard = teks jawaban
PASS  UI: jawaban LLM ter-stream bertahap (7 tahap), bersitasi, badge mode LLM   (scripts/ui_llm_check.py)
      panjang teks teramati selama streaming: [17, 29, 43, 56, 73, 90, 133]
```

`scripts/ui_llm_check.py` memakai server OpenAI-compatible tiruan (HTTP/1.1 chunked SSE) lewat provider **Custom**
karena tidak ada API key asli di lingkungan uji. Prompt sistem, konteks berlabel `[S1]`, dan `stream=true` terverifikasi
pada request yang diterima server tiruan.

Log server Streamlit setelah seluruh uji UI: **tidak ada warning, error, maupun traceback** (selain
`ConnectionResetError` saat browser uji ditutup, yang normal).

## 3. Uji jaringan nyata ke provider (key sengaja tidak valid)

Memastikan pemetaan error berbahasa Indonesia bekerja terhadap API asli:

| Provider | Hasil `test_connection` | Latensi |
|---|---|---|
| Groq | `auth` — "API key Groq salah atau tidak punya akses. Periksa kembali key di Settings." | 268 ms |
| Google Gemini | `auth` — "API key Google Gemini salah atau tidak punya akses…" *(setelah perbaikan, lihat §5)* | ±235 ms |
| OpenRouter | `auth` — "API key OpenRouter salah atau tidak punya akses…" | 316 ms |
| Cerebras | `auth` — "API key Cerebras salah atau tidak punya akses…" | 528 ms |
| Ollama (tidak terpasang) | `network` — "Tidak bisa terhubung ke Ollama (lokal). Periksa koneksi internet / alamat server." | — |
| Groq tanpa key | "API key Groq belum diisi. Tambahkan di Settings atau env GROQ_API_KEY." | — |

Ingest URL publik nyata: `https://example.com` → judul "Example Domain", teks bersih.

## 4. Matriks fitur F1–F14

| Fitur | Bukti |
|---|---|
| F1 State kosong + CTA | Uji tambahan F1 (3 langkah), `screenshots/00-empty.png` |
| F2 Capture | UI: tempel teks, unggah txt+csv, dedupe; smoke: DOCX, CSV, URL; tes: pdf/docx/csv/json/md/txt, batas 5 MB |
| F3 Storage | UI: edit → versi 2 → Trash → pulihkan; tes: versi/restore versi/purge/backup; `screenshots/07b-trash.png` |
| F4 Index | Smoke: stale → build → inkremental 0 rechunk; UI: tombol reindex; tes stale/inkremental; `screenshots/08-index.png` |
| F5 Retrieval | Tes ranking 6 kueri, ambang luar domain, sinonim, filter kategori/tag/tanggal, MMR; slider top-k & ambang di Chat |
| F6 Answering | UI: badge, chip sitasi, not-found + saran, 3 lanjutan; LLM streaming bertahap 7 tahap; budget 6000 karakter (tes) |
| F7 Chat | UI: multi-turn, sesi baru, pin, regenerate, salin (clipboard), feedback 👍 |
| F8 Source viewer | UI: panel sumber dengan potongan disorot, dokumen penuh, metadata, tombol buka di Library; `screenshots/03-source-panel.png` |
| F9 Log | UI: tabel, filter, ekspor CSV/JSON, analisis tak terjawab; smoke: ekspor & feedback tergabung |
| F10 Admin | UI: login admin, backup, edit, Trash; tes: hash SHA-256, lockout 5×, ganti password, impor backup |
| F11 Settings | UI: test koneksi memberi pesan nyata; jaringan nyata §3; simpan hanya admin |
| F12 Dashboard | UI + `screenshots/01-dashboard.png`, `13-dashboard-light.png` |
| F13 Seed | 12 dokumen, idempoten; tombol muat contoh dari state kosong |
| F14 Health | UI: tabel pemeriksaan; `screenshots/12-health.png` |

## 5. Bug yang ditemukan dan diperbaiki selama QA

| # | Temuan | Perbaikan |
|---|---|---|
| 1 | Pertanyaan luar domain ("harga saham bitcoin hari ini") terjawab karena kata umum "hari" cocok | Keyakinan dikali √cakupan IDF + pencocokan sub-kata; ambang 0,14 (D4) |
| 2 | Rewrite multi-turn membuat pertanyaan baru yang tak terkait lolos ambang | Cakupan dihitung dari pertanyaan asli; rewrite hanya untuk pertanyaan pendek/berujuk (D5) |
| 3 | MMR meloloskan dua dokumen identik berbeda judul | Ambang duplikat 0,92 → 0,85 (D6) |
| 4 | Sorotan potongan sumber hanya baris pertama (Markdown memecah blok HTML pada baris kosong) | `esc_block` mengubah newline menjadi `<br>` |
| 5 | Toggle tema mereset sesi (`set_option` runtime) | Tema via CSS token + `?theme=` (D7) |
| 6 | Grafik/tabel tetap gelap di tema terang; selectbox/date input react-aria tidak tertata | Altair bertema + tabel HTML; selektor CSS baru (D8, D9) |
| 7 | Error key Gemini (HTTP 400, body berbentuk list) tidak dikenali sebagai error key | Deteksi "valid API key" + parsing body list |
| 8 | Warning Streamlit: `use_container_width`, `components.v1.html` usang; konflik state selectbox sesi | `width="stretch"`, `st.iframe`, inisialisasi state tanpa `index` |
| 9 | Potensi XSS: teks jawaban disisipkan ke `<script>` tombol Salin hanya dengan `json.dumps` | `theme.js_string` meng-escape `< > &` + tes unit |
| 10 | Token SSE tertahan buffer 512 B `iter_lines` | `iter_lines(chunk_size=None)`; diverifikasi streaming bertahap di UI |

## 6. Batasan pengujian

- Tidak ada API key asli di lingkungan uji, sehingga jawaban LLM sungguhan tidak diuji. Jalur LLM diuji penuh lewat server
  OpenAI-compatible tiruan, dan konektivitas/pemetaan error diuji terhadap API asli dengan key tidak valid.
- Uji UI berjalan di Chromium desktop 1440×900; browser lain dan layar sempit tidak diuji otomatis.
- Docker image tidak di-build di lingkungan uji (Docker tidak terpasang); `Dockerfile` mengikuti perintah yang sama
  dengan yang lulus uji di atas.

## 7. Iterasi 2 — peningkatan fitur KM & evaluasi (diuji 26 Nov 2026)

Fitur baru: pengingat tinjauan dokumen, Simpan jawaban sebagai FAQ, celah pengetahuan bertugas (PIC/status, tertutup
otomatis), stemmer Indonesia ringan, evaluasi retrieval terukur. 7 tes unit baru (stemmer, metrik evaluasi, FAQ + duplikat
+ penolakan not-found, tinjauan, status celah, migrasi skema lama, FAQ dihitung sebagai sumbernya).

```
$ pytest -q
45 passed
$ python scripts/evaluate.py
Set uji: 27 pertanyaan dalam domain + 8 luar domain · ambang 0.14
Hit@1 100.0% · Hit@3 100.0% · MRR 1.000
Dalam domain diterima 100.0% · luar domain ditolak 100.0% · akurasi ambang 100.0% · 0.078 dtk
(sebelum stemmer: Hit@1 96.3% · MRR 0.972 — "Apa yang dibawa di hari pertama kerja?" di peringkat 4)
$ python scripts/smoke_test.py
SMOKE TEST LULUS ✅
$ python scripts/ui_check.py
PASS  Library: tinjauan dokumen usang (KM maintenance)   3 dokumen lama terdeteksi → 'Masih valid' → tersisa 2
PASS  Chat: simpan jawaban sebagai FAQ                   jawaban → dokumen kategori FAQ di Library
PASS  Log: tugaskan & tutup celah pengetahuan            PIC ditugaskan → tambah dokumen dari celah → status Selesai
PASS  Health: evaluasi retrieval                         Hit@1 100%
… (22 langkah lama tetap PASS)
26/26 langkah lulus
$ python scripts/ui_llm_check.py
PASS  UI: jawaban LLM ter-stream bertahap ( 7 tahap ), bersitasi, badge mode LLM
PASS  state kosong → muat contoh → Dashboard 'Perlu ditinjau (3)'
```

Temuan saat iterasi 2 dan perbaikannya:
- Setelah pengguna menyimpan FAQ, evaluasi di UI turun ke Hit@1 93% karena FAQ (benar) mengalahkan dokumen sumber →
  evaluasi kini memetakan FAQ ke dokumen rujukannya (D18).
- Penambahan kolom `reviewed_at` memecah `INSERT` posisi tetap → kolom eksplisit + migrasi otomatis, diuji dengan skema lama.
- Log server Streamlit setelah seluruh uji: bersih (tanpa warning/error).

## 8. Iterasi 3 — uji eksploratif & instalasi bersih (26 Nov 2026)

**Instalasi bersih:** virtualenv baru → `pip install -r requirements.txt` → salinan repo tanpa data →
`45 passed`, `SMOKE TEST LULUS ✅` (streamlit 1.67.0, scikit-learn 1.9.1). `requirements.txt` lengkap.

**Uji eksploratif (`scripts/ui_explore.py`, 14 skenario di luar `ui_check`):**

```
PASS  Capture: PDF/DOCX asli + berkas rusak/kosong   PDF+DOCX tersimpan, PDF rusak & berkas kosong ditolak dengan pesan
PASS  Capture: berkas > 5 MB                          ditolak uploader ("File must be 5.0MB or smaller")
PASS  Capture: URL tidak valid / SSRF                 domain salah & alamat lokal ditolak dengan pesan Indonesia
PASS  Keamanan: HTML/script di judul & isi dokumen    tampil sebagai teks; tidak ada <img> di DOM, tidak ada alert
PASS  Chat: input kosong/panjang/simbol               spasi diabaikan, 2000 karakter & simbol tanpa error
PASS  Chat: filter kategori                           filter Keuangan → dokumen cuti (HR) tidak dikutip
PASS  Library: aksi massal + hapus permanen           tag massal, Trash massal, hapus permanen (tombol nonaktif sebelum dicentang)
PASS  Admin: unduh & impor backup lewat UI            14 dokumen diunduh & diimpor ulang (duplikat dilewati)
PASS  Log: unduh ekspor CSV & JSON                    berkas valid
PASS  Settings: ganti password (salah)                ditolak
PASS  Log: bersihkan log (admin)                      → state kosong
PASS  HP 390px: dashboard / chat / library            tanpa scroll horizontal
```

**Bug nyata yang ditemukan & diperbaiki:**

| # | Temuan | Perbaikan | Bukti |
|---|---|---|---|
| 11 | Pertanyaan mandiri pendek ("Berapa hari cuti tahunan?") setelah pertanyaan lain dijawab "belum ada di KB" (skor 0) karena rewrite multi-turn menambahkan kata dari giliran sebelumnya | Cari dengan pertanyaan asli **dan** versi rewrite, pakai keyakinan tertinggi | tes `test_standalone_question_not_polluted_by_history`; kasus nyata kini 0,334 → dokumen cuti |
| 12 | Stemmer tidak konsisten untuk peluluhan nasal (meminjam→"injam", dipinjam→"pinjam"; menyimpan→"yimp") | Aturan peluluhan meny/peny→s, mem/pem→p, men/pen→t + prefiks pem/pen/peny | tes `test_nasal_stemming_consistent`; evaluasi tetap Hit@1 100% |
| 13 | Di HP, sidebar terbuka paksa dan menutupi ±70% layar | `initial_sidebar_state="auto"`, lebar 280 px hanya ≥ 768 px, padding mobile 16 px | screenshot HP; desktop tetap 280 px |
| 14 | Lebar sidebar desktop ternyata 300 px (selektor CSS tidak cocok) | Selektor `[data-collapsed="false"]` | terukur 280 px |
| 15 | Pilihan aksi massal tetap berisi dokumen yang sudah dipindah ke Trash | Pilihan dikosongkan setelah Trash | `ui_explore` |

Regresi setelah perbaikan: `pytest` **47 passed**, evaluasi Hit@1/Hit@3/MRR **100%/100%/1,000**, smoke test lulus,
`ui_check` **26/26**, `ui_explore` **14/14**, `ui_llm_check` lulus, log server bersih.

## 9. Iterasi 4 — audit keamanan & ketahanan (27 Nov 2026)

Audit kode manual pada jalur berisiko; tiap dugaan dibuktikan dulu (reproduksi), baru diperbaiki dan dikunci dengan tes
yang **gagal pada kode lama dan lulus pada kode baru**.

| # | Temuan | Dampak | Perbaikan | Tes |
|---|---|---|---|---|
| 16 | **SSRF lewat redirect** pada impor URL: hanya host awal yang dicek; `requests` mengikuti redirect ke `127.0.0.1` | Pengunjung deploy publik bisa membaca layanan internal server | Redirect diikuti manual (maks. 5), setiap lompatan dicek | `test_fetch_url_blocks_redirect_to_private` (terbukti gagal di kode lama) |
| 17 | **SSRF lewat "Test koneksi"** provider Custom oleh non-admin (Base URL bebas) | Server bisa disuruh POST ke alamat internal | Tombol tes Custom dikunci untuk non-admin | Playwright: tombol nonaktif |
| 18 | Batas login admin per **nama form** | 4 form × 5 = 20 tebakan/5 menit; orang lain bisa mengunci admin | Batas 5 per sesi browser + rem global 20 per 5 menit | `test_auth_global_bruteforce_cap` |
| 19 | Keterangan "password admin123" selalu tampil | Menyesatkan setelah password diganti; membocorkan password default di deploy publik | Hanya tampil bila password masih default, dengan peringatan | — |
| 20 | Impor backup: pesan error mentah; dokumen bertipe salah (`tags: 5`) **tersimpan** dan merusak Library | Data korup permanen | Validasi + normalisasi per dokumen, SHA-256 dihitung ulang, impor atomik dengan pesan Indonesia | `test_import_rejects_malformed_backup_atomically` |
| 21 | Gambar Markdown `![](url)` di isi dokumen/LLM dimuat dari server luar | Kebocoran privasi/pelacakan pembaca | `theme.safe_md` mengubahnya jadi tautan biasa (juga saat streaming) | `test_safe_md_neutralizes_remote_images` |
| 22 | Pertanyaan berisi spasi saja tidak dijaga di kode | Bergantung pada perilaku Streamlit | Dijaga eksplisit | — |

Verifikasi jaringan nyata setelah perbaikan #16: `https://example.com`, `http://example.com` (redirect ke https), dan
`https://github.com/streamlit` (redirect) tetap berhasil diimpor.

Regresi: `pytest` **51 passed**, smoke test lulus, evaluasi Hit@1 100% / MRR 1,000, `ui_check` **26/26**,
`ui_explore` **14/14**, `ui_llm_check` lulus. Log server hanya berisi `ConnectionResetError` (browser uji ditutup) dan
peringatan pypdf untuk PDF rusak yang memang sengaja diuji.

**Risiko yang diterima (didokumentasikan, tidak diubah):** hash admin SHA-256 tanpa salt (diwajibkan spesifikasi);
API key yang disimpan lewat Settings tersimpan teks biasa di `data/config.json` (disarankan memakai env/secrets);
Capture terbuka untuk semua pengunjung (D11), sehingga deploy publik bisa menerima dokumen sampah; kuota LLM gratis bisa
dihabiskan pengunjung; *prompt injection* dari isi dokumen hanya dimitigasi oleh prompt sistem yang ketat; jawaban yang
di-regenerate tetap tercatat sebagai pencarian terpisah di log.

## 10. Iterasi 5 — penyempurnaan UI/UX (27 Nov 2026)

| # | Masalah UX | Perbaikan |
|---|---|---|
| 1 | Tombol "Deploy" & menu ⋮ bawaan Streamlit tampil (kesan prototipe) | `toolbarMode = "minimal"` + CSS menyembunyikan toolbar |
| 2 | Logo di bawah menu navigasi | Logo SVG (versi gelap/terang) di atas sidebar lewat `st.logo` |
| 3 | Jawaban mode ekstraktif berupa 2 potongan penuh (±1.500 karakter) | Hanya 2–3 kalimat paling relevan per kutipan (utamakan baris berangka, hindari judul & potongan setengah kalimat); kutipan kedua hanya bila skornya ≥ 60% kutipan pertama → ±600–1.000 karakter |
| 4 | Chip sitasi berulang untuk dokumen yang sama, sumber yang tak dikutip ikut tampil | Satu chip per dokumen (`[S1] [S2] Judul`), hanya sumber yang dikutip; sisanya diringkas "+N potongan lain"; 2 kolom saat panel sumber terbuka |
| 5 | Saran lanjutan kaku ("…(tidak memotong cuti tahunan) menurut Kebijakan…") | Kalimat ringkas: "Bagaimana ketentuan cuti sakit?", "Bagaimana prosedur pengajuan cuti karyawan?" |
| 6 | Tombol "Salin" turun beberapa piksel, tanpa ikon | Tinggi 40 px seragam (terukur y=442 px sama dengan tombol lain) + ikon |
| 7 | Ikon emoji warna-warni di navigasi & tombol aksi | Ikon Material seragam; label "Regenerate" → "Ulangi", "Simpan sebagai FAQ" → "Jadikan FAQ" (Bahasa Indonesia) |

Regresi: `pytest` 51 passed, smoke test lulus, evaluasi Hit@1 100%, `ui_check` 26/26, `ui_explore` 14/14,
`ui_llm_check` lulus. Screenshot di `screenshots/` diperbarui dari run terakhir.

