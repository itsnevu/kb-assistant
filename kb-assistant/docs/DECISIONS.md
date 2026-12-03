# Catatan Keputusan (Decision Log)

Keputusan yang diambil saat spesifikasi ambigu atau saat pendekatan pertama gagal.

| # | Keputusan | Alasan / alternatif |
|---|---|---|
| D1 | Proyek dibuat di subfolder `kb-assistant/` dengan **repo git sendiri** | Folder kerja sudah berisi proyek Next.js; stack terkunci melarang Node. Repo terpisah menjaga kedua proyek tidak saling mengotori. |
| D2 | **SQLite** untuk semua entitas relasional + **JSONL** sebagai jejak audit knowledge log | Spesifikasi menyebut "JSONL + SQLite". SQLite memberi transaksi atomik, join feedback↔log, dan filter cepat; JSONL append-only memudahkan audit/ekspor mentah. |
| D3 | Tulis atomik (`*.tmp` → `os.replace`) untuk `config.json` dan `index.pkl`; SQLite memakai transaksi + WAL | Memenuhi "tulis atomik"; SQLite sudah atomik per transaksi. |
| D4 | Normalisasi BM25 **absolut** `s/(s+6)` dan keyakinan dikali **√ cakupan IDF** | Iterasi 1 memakai normalisasi relatif → skor teratas selalu tinggi sehingga "harga saham bitcoin" terjawab. Iterasi 2 menambahkan cakupan IDF; iterasi 3 menambahkan pencocokan sub-kata (lapor ~ dilaporkan) dan stopword tanya. Ambang default **0,14** memisahkan data uji dalam domain (≥ 0,148) dan luar domain (≤ 0,118). |
| D5 | Rewrite pertanyaan lanjutan **deterministik** (tanpa LLM) dan cakupan dihitung dari **pertanyaan asli** | Aplikasi harus jalan tanpa key. Ditemukan bug: pertanyaan baru yang tak terkait ikut diperkaya kata dari giliran lalu sehingga lolos ambang; diperbaiki dengan menghitung cakupan dari pertanyaan asli dan hanya me-rewrite bila pendek (< 4 kata isi) atau mengandung kata rujukan. |
| D6 | Batas duplikat MMR 0,85 (bukan 0,92) | Tes menunjukkan dua dokumen identik berbeda judul memiliki kemiripan ~0,9 dan lolos. |
| D7 | **Tema terang/gelap via CSS token**, bukan `theme.base` runtime | Mencoba `st._config.set_option("theme.base")` saat runtime: mengubah konfigurasi global server dan mereset sesi browser sehingga pilihan hilang. Alternatif: CSS token + preferensi di `?theme=light` agar bertahan saat reload. |
| D8 | Grafik memakai **Altair dengan warna token** dan tabel read-only memakai **tabel HTML bertema**; `st.data_editor` diganti multiselect | Grafik Vega dan grid `st.dataframe` digambar di canvas memakai tema bawaan (gelap) sehingga rusak di tema terang. |
| D9 | Selektor CSS untuk widget **react-aria** Streamlit 1.67 (`[role=group]`, `stTextInputRootElement`) | Streamlit 1.67 tidak lagi memakai baseweb untuk selectbox/date input; selektor lama tidak berpengaruh (ditemukan lewat inspeksi DOM Playwright). |
| D10 | Halaman Settings dapat **dilihat & diuji** semua orang, tetapi **disimpan** hanya oleh admin | Mencegah pengunjung deploy publik mengganti provider/API key. |
| D11 | Capture terbuka untuk semua pengguna; edit/hapus/backup khusus admin | Proses KM mendorong kontribusi; aksi destruktif dibatasi. |
| D12 | Ingest URL memblokir IP privat/loopback | Mencegah SSRF di deploy publik. Smoke test memakai `allow_private=True` dengan server lokal. |
| D13 | `KB_AUTOSEED=1` di Dockerfile/secrets | Hosting gratis memakai disk sementara; demo tetap berisi data setelah restart. Penanda `.seeded` mencegah dokumen contoh muncul lagi setelah pengguna menghapusnya. |
| D14 | Uji UI otomatis memakai **Playwright** (`scripts/ui_check.py`) sebagai alat QA opsional, tidak masuk `requirements.txt` | Spesifikasi mengizinkan "Playwright atau curl"; Playwright hanya dibutuhkan saat QA, bukan runtime. |
| D15 | Model default **Groq `llama-3.1-8b-instant`** | Gratis, latensi rendah, kuota harian besar; dapat diganti di Settings. |
| D16 | Tombol "Salin" memakai komponen HTML kecil dengan `navigator.clipboard` + fallback `execCommand` | Streamlit tidak punya API clipboard bawaan. |
| D17 | **Stemmer Indonesia ringan** buatan sendiri (bukan Sastrawi) | Evaluasi menunjukkan "dibawa" ≠ "bawa" menurunkan Hit@1 ke 96,3%. Stemmer satu-prefiks-satu-sufiks menaikkan Hit@1 ke 100% tanpa dependensi baru (stack terkunci). |
| D18 | Evaluasi menganggap hit pada dokumen **FAQ** sebagai hit dokumen rujukannya | FAQ hasil chat memang seharusnya menjadi jawaban teratas; tanpa ini, metrik turun palsu (93%) setelah pengguna menyimpan FAQ. |
| D19 | Tinjauan memakai kolom `reviewed_at` terpisah dari `updated_at` | "Masih valid" tidak boleh membuat versi baru; migrasi `ALTER TABLE` otomatis untuk database lama. |
| D20 | Seed memberi 3 dokumen tanggal pembaruan lama (2024–awal 2025) | Agar fitur Tinjauan langsung bisa didemokan. Hanya pada data contoh fiktif. |
| D21 | Celah ditutup otomatis saat dokumen disimpan dari tombol "Tambah dokumen" sebuah celah | Menghubungkan Retrieval → Capture tanpa langkah manual; bisa dibatalkan dengan "Lupakan celah". |
| D22 | Redirect pada impor URL diikuti **manual** dengan pengecekan IP tiap lompatan | `allow_redirects=True` bawaan `requests` melewati blokir SSRF. |
| D23 | Rate limit login: 5 per sesi browser + 20 global per 5 menit | Kompromi antara mencegah brute-force dari banyak sesi dan tidak mudah mengunci admin asli. |
| D24 | Gambar Markdown dinetralkan, tautan biasa dipertahankan | Mencegah pelacakan pembaca tanpa menghilangkan rujukan URL di dokumen. |
| D25 | Impor backup memvalidasi dan **menghitung ulang SHA-256** isi dokumen | Hash dari berkas tidak dipercaya; dedupe harus tetap jujur. |

