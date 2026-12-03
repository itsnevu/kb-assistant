# Dokumentasi Proyek — KB Assistant: Knowledge Retrieval Assistant berbasis RAG

**Mata kuliah:** Knowledge Management · **Jenis:** Final project individu
**Proses KMS yang didukung:** Knowledge Retrieval (dengan dukungan Capture, Storage, dan Sharing)
**Fungsi AI:** Retrieval-Augmented Generation (RAG) + pencarian semantik leksikal hybrid

---

## 1. Pendahuluan: relasi AI dan Knowledge Management

Knowledge Management (KM) adalah rangkaian proses organisasi untuk **menciptakan/menangkap, menyimpan,
menemukan kembali, dan membagikan** pengetahuan agar dapat dipakai ulang. Di banyak organisasi, pengetahuan
eksplisit tersebar dalam SOP, kebijakan, notulen, dan dokumen proyek. Masalah klasiknya bukan ketiadaan dokumen,
melainkan **sulitnya menemukan jawaban yang tepat di dalamnya**: pencarian kata kunci biasa hanya mengembalikan
daftar berkas, karyawan harus membaca panjang lebar, dan pertanyaan yang sama terus diulang ke divisi HR atau IT.

Kecerdasan buatan memperkuat siklus KM pada tiga titik:

1. **Retrieval semantik** — model representasi teks (TF-IDF, BM25) dan kemiripan kosinus menemukan *potongan*
   dokumen yang relevan, bukan sekadar berkas.
2. **Generasi bahasa (LLM)** — merangkum potongan tersebut menjadi jawaban ringkas dalam bahasa alami. Teknik
   **RAG** membatasi LLM agar hanya menjawab dari konteks yang diambil sehingga mengurangi halusinasi dan
   menjaga keterlacakan (*traceability*) lewat sitasi.
3. **Analitik penggunaan** — setiap pertanyaan dan tingkat keyakinannya menjadi data tentang **celah
   pengetahuan** (*knowledge gap*): topik yang sering ditanyakan tetapi belum terdokumentasi. Ini menutup siklus
   KM: hasil *sharing* menjadi masukan untuk *capture* berikutnya.

KB Assistant mewujudkan ketiganya dalam satu aplikasi web ringan yang dapat dijalankan tanpa biaya.

## 2. Fitur per komponen KM

### 2.1 Knowledge Capture
- **Unggah multi-berkas** (seret & lepas, maks 30 berkas/batch, 5 MB/berkas): PDF (pypdf), DOCX termasuk tabel
  (python-docx), CSV (baris → kalimat `kolom: nilai`), JSON (diratakan menjadi `kunci.sub: nilai`), MD, TXT.
- **Tempel teks** untuk notulen/FAQ, dan **impor URL**: halaman diambil, elemen `script/nav/footer/aside`
  dibuang, teks utama diambil dari `<main>`/`<article>`. Alamat jaringan privat diblokir (anti-SSRF).
- **Metadata**: judul (otomatis dari nama berkas/baris pertama/judul halaman), kategori (pilih atau buat baru),
  tag, pemilik, sumber.
- **Deduplikasi SHA-256** atas isi ternormalisasi, dengan pesan jelas termasuk bila duplikatnya ada di Trash.
- Halaman Capture menerima "petunjuk celah pengetahuan" dari Dashboard/Log sehingga pertanyaan tak terjawab
  bisa langsung ditindaklanjuti.

![Capture](screenshots/05b-upload.png)

### 2.2 Knowledge Storage
- **SQLite (mode WAL)** untuk dokumen, versi, chunk, sesi, pesan, feedback, dan log; **JSONL append-only**
  (`knowledge_log.jsonl`) sebagai jejak audit. Konfigurasi dan indeks ditulis **atomik** (berkas sementara →
  `os.replace`) sehingga tidak korup bila proses terhenti.
- **Versi**: setiap edit menyimpan versi lama ke `doc_versions`; versi lama dapat dilihat dan dipulihkan.
- **Soft delete → Trash → Pulihkan / Hapus permanen** dengan dialog konfirmasi.
- **Backup & impor JSON** (dokumen, versi, sesi, pesan, feedback, log) dan **aksi massal** (Trash, ubah kategori,
  tambah tag) di balik gerbang password admin (hash SHA-256, pembatasan 5 percobaan/5 menit).

![Library](screenshots/06-library.png)

### 2.3 Knowledge Retrieval
- **Chunking** 700 karakter dengan overlap 140, memotong di batas paragraf/kalimat; tiap chunk menyimpan
  offset awal–akhir agar bagian yang dikutip dapat disorot di dokumen asli.
- **Indeks hybrid**: TF-IDF kata (unigram+bigram, sublinear TF, stopword Indonesia), TF-IDF karakter 3–5 gram
  (tahan salah ketik & imbuhan), dan BM25Okapi. Skor gabungan:
  `0,45·cos(word) + 0,20·cos(char) + 0,35·BM25/(BM25+6)`.
- **Ekspansi sinonim** kecil domain kantor (cuti↔izin, pengadaan↔pembelian, vendor↔pemasok, gaji↔upah, …).
- **MMR** (λ = 0,7) membuang potongan yang nyaris identik agar konteks beragam.
- **Filter** kategori, tag, rentang tanggal pembaruan; **slider top-k** dan **ambang keyakinan**.
- **Keyakinan** = skor teratas × √(cakupan kata kueri berbobot IDF). Di bawah ambang (default 0,14), sistem
  menjawab *"Informasi ini belum ada di knowledge base."* dan menyarankan menambah dokumen.
- **Indeks inkremental + deteksi stale**: hanya dokumen yang versinya berubah yang dipotong ulang; peringatan
  muncul di sidebar, Dashboard, dan tab Indeks; pencarian menyegarkan indeks otomatis bila stale.

### 2.4 Knowledge Sharing
- **Jawaban RAG bersitasi** dengan **chip `[S1]` yang dapat diklik** → **panel sumber** di samping berisi
  potongan yang dikutip, dokumen lengkap dengan bagian tersorot, metadata, dan tombol "Buka di Library".
- **Badge keyakinan** berwarna (Tinggi/Sedang/Rendah/Tidak ditemukan), mode jawaban, provider, dan latensi.
- **Multi-turn**: pertanyaan lanjutan ("kalau direktur?") ditulis ulang memakai 3 giliran terakhir.
  Sesi baru, pin sesi, hapus sesi, **ulangi jawaban (regenerate)**, **salin jawaban**, dan **feedback 👍/👎** tersimpan.
- **3 pertanyaan lanjutan** disarankan dari judul bagian dokumen sumber.
- **Knowledge Log**: seluruh pencarian beserta keyakinan, sumber teratas, mode, latensi, dan feedback; filter
  teks/status/feedback/tanggal; **ekspor CSV/JSON**; **analisis tak terjawab** (pengelompokan pertanyaan mirip +
  kata kunci celah).
- **Dashboard**: jumlah dokumen/chunk/kueri, distribusi kategori, grafik cakupan jawaban per hari, 5 pertanyaan
  tak terjawab teratas.

![Chat — mode LLM streaming bersitasi](screenshots/02b-chat-llm.png)
![Log](screenshots/10-gap.png)

### 2.5 Siklus KM yang tertutup

Tiga mekanisme membuat pengetahuan **terus bertumbuh dan terawat**, bukan sekadar disimpan:

| Mekanisme | Alur | Proses KM |
|---|---|---|
| **Jadikan jawaban FAQ** | Jawaban bersitasi yang dinilai berguna → 1 klik → dokumen kategori *FAQ* (dengan daftar dokumen rujukan) → langsung terindeks | Sharing → Capture |
| **Celah pengetahuan bertugas** | Pertanyaan tak terjawab dikelompokkan → admin menetapkan PIC dan status (*Terbuka/Ditugaskan/Selesai/Diabaikan*) → PIC menambah dokumen dari tombol celah → celah otomatis *Selesai* dan tertaut ke dokumennya | Retrieval → Capture |
| **Pengingat tinjauan** | Dokumen yang tidak diperbarui/ditinjau > N bulan (default 12) ditandai *Perlu ditinjau* di Library dan Dashboard → pemilik memperbarui (versi baru) atau menandai *Masih valid* | Storage (pemeliharaan) |

![Celah pengetahuan](screenshots/10b-gap-closed.png)

## 3. Arsitektur

```mermaid
flowchart LR
    A[Capture<br/>berkas · teks · URL] --> B[Storage<br/>SQLite + JSONL<br/>versi · Trash]
    B --> C[Chunk 700/140]
    C --> D[Index<br/>TF-IDF word+char · BM25]
    Q[Pertanyaan] --> R[Retrieve<br/>hybrid · filter · MMR<br/>ambang keyakinan]
    D --> R
    R --> P[Prompt RAG<br/>konteks ≤ 6000 karakter]
    P --> L{LLM tersedia?}
    L -->|ya| G[Jawaban streaming<br/>bersitasi]
    L -->|tidak/gagal| E[Ekstraktif<br/>2 potongan + skor]
    G --> S[Log · Feedback · Ekspor]
    E --> S
    S -->|celah pengetahuan| A
```

Rincian lapisan, model data, dan diagram ER ada di [ARSITEKTUR.md](ARSITEKTUR.md). Seluruh akses data melewati
`core/store.py`; UI tidak pernah menyentuh SQLite langsung.

## 4. Justifikasi model dan teknik

| Pilihan | Alasan |
|---|---|
| **Hybrid TF-IDF + BM25** (bukan embedding neural) | Berjalan di CPU tanpa unduhan model ratusan MB, deterministik, cepat (indeks 40 chunk < 0,2 dtk), cocok untuk korpus kecil–menengah berbahasa Indonesia. BM25 unggul untuk istilah persis (angka, kode dokumen); TF-IDF karakter menangani imbuhan Indonesia (lapor ↔ dilaporkan) tanpa stemmer. |
| **MMR** | Dokumen kebijakan sering berulang; MMR menjaga konteks LLM tetap beragam dalam budget 6000 karakter. |
| **Keyakinan absolut + cakupan IDF** | Normalisasi relatif (dibagi skor maksimum) selalu memberi 1,0 pada hasil teratas sehingga ambang tidak bermakna. Pendekatan absolut terbukti memisahkan pertanyaan dalam domain (0,25–0,45) dari di luar domain (< 0,12) pada data uji. |
| **LLM via API OpenAI-compatible** | Satu antarmuka untuk 6 provider gratis/lokal (Groq `llama-3.1-8b-instant` sebagai default karena cepat dan gratis; Gemini Flash, OpenRouter `:free`, Cerebras, Ollama lokal). Temperature rendah (0,2) untuk jawaban faktual. |
| **Prompt RAG ketat** | Jawab hanya dari konteks, tiap klaim diberi `[Sn]`, kalimat baku bila tidak ada, larangan mengarang angka/tanggal/nama, akhiri dengan baris "Sumber:" (ditambahkan otomatis bila model lupa). |
| **Fallback ekstraktif** | Menjamin aplikasi tetap berguna tanpa key, saat kuota habis, atau jaringan putus — sesuai prinsip KMS yang harus andal. |

### Hasil evaluasi kuantitatif

Set uji berlabel (`core/evaluate.py`): 27 pertanyaan dalam domain berupa parafrasa, sinonim, dan pertanyaan berangka atas 12
dokumen contoh, ditambah 8 pertanyaan di luar domain. Jalankan `python scripts/evaluate.py` atau tombol di halaman Health.

| Konfigurasi | Hit@1 | Hit@3 | MRR | Luar domain ditolak (ambang 0,14) |
|---|---|---|---|---|
| Hybrid tanpa stemmer | 96,3% | 96,3% | 0,972 | 100% |
| **Hybrid + stemmer ringan (final)** | **100%** | **100%** | **1,000** | **100%** |

Sapuan ambang: 0,08 → 38% pertanyaan luar domain ditolak; 0,10 → 62%; **0,12–0,14 → 100% ditolak dan 100% pertanyaan dalam
domain diterima**; ≥ 0,16 mulai menolak pertanyaan sah. Inilah dasar pemilihan ambang default 0,14. Catatan: set uji kecil
dan disusun penulis, jadi angka ini membuktikan konfigurasi bekerja pada korpus contoh, bukan menjamin performa di korpus lain.

![Evaluasi](screenshots/12b-evaluation.png)

## 5. Tangkapan layar

| | |
|---|---|
| ![Dashboard](screenshots/01-dashboard.png) Dashboard (gelap) | ![Dashboard terang](screenshots/13-dashboard-light.png) Dashboard (terang) |
| ![Sumber](screenshots/03-source-panel.png) Panel sumber dengan sorotan | ![Tidak ditemukan](screenshots/04-not-found.png) Penanganan "belum ada di KB" |
| ![Admin](screenshots/07-admin.png) Admin & backup | ![Health](screenshots/12-health.png) Health check |

## 6. Batasan

- **Retrieval leksikal**: sinonim di luar kamus kecil dan parafrasa jauh (mis. "kapan saya boleh libur panjang"
  vs "cuti tanpa gaji") dapat terlewat; embedding neural akan lebih kuat tetapi menambah dependensi besar.
- **PDF hasil scan** (gambar) tidak dapat dibaca karena tidak ada OCR.
- **Penyimpanan lokal**: di Streamlit Community Cloud/HF Spaces gratis, disk bersifat sementara — data hilang saat
  aplikasi tidur/di-restart. Gunakan fitur **backup JSON** secara berkala atau volume persisten.
- **Satu peran admin** dengan password bersama; belum ada akun per pengguna/SSO, sehingga atribusi feedback
  bersifat anonim.
- **Tema** berganti lewat CSS; preferensi tema per pengguna disimpan di URL (`?theme=light`), sedangkan tema
  default bersifat global.
- **Stemmer ringan**: hanya membuang satu prefiks dan satu sufiks umum; kata berimbuhan kompleks bisa salah dipotong.
- **Evaluasi**: set uji 35 pertanyaan disusun penulis berdasarkan dokumen contoh, bukan dari pengguna nyata.
- **Skala**: indeks dibangun ulang di memori; cocok hingga ribuan dokumen, bukan jutaan.
