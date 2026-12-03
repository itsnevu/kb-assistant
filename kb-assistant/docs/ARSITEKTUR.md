# Arsitektur KB Assistant

## Alur utama: Capture → Chunk → Index → Retrieve → Prompt → Answer → Log

```mermaid
flowchart LR
    subgraph CAPTURE["1 · Capture"]
        F[Berkas<br/>pdf/docx/txt/md/csv/json] --> X[ingest.extract_bytes]
        T[Tempel teks] --> V
        U[URL] --> H[ingest.fetch_url<br/>+ html_to_text]
        X --> V[store.add_document<br/>validasi + SHA-256 dedupe]
        H --> V
    end
    subgraph STORAGE["2 · Storage"]
        V --> DB[(SQLite WAL<br/>documents · doc_versions<br/>chunks · sessions · messages<br/>feedback · query_log)]
        DB -. edit .-> VER[doc_versions]
        DB -. hapus .-> TR[Trash<br/>deleted_at]
    end
    subgraph INDEX["3 · Chunk & Index"]
        DB --> C[chunker.chunk_text<br/>700 / overlap 140]
        C --> IX[index.refresh<br/>inkremental per versi]
        IX --> P[(index.pkl<br/>TF-IDF word 1-2g<br/>TF-IDF char 3-5g<br/>BM25Okapi)]
    end
    subgraph RETRIEVE["4 · Retrieve"]
        Q[Pertanyaan] --> RW[answer.rewrite_query<br/>3 giliran terakhir]
        RW --> EX[expand_query<br/>sinonim]
        EX --> S[retrieve.search<br/>0.45·cos word + 0.20·cos char<br/>+ 0.35·BM25/(BM25+6)]
        P --> S
        S --> FL[filter kategori/tag/tanggal]
        FL --> M[MMR λ=0.7<br/>buang duplikat]
        M --> CF[keyakinan = skor × √cakupan IDF]
    end
    subgraph ANSWER["5 · Prompt & Answer"]
        CF -->|≥ ambang| CTX[build_context<br/>≤ 6000 karakter]
        CF -->|< ambang| NF["'Informasi ini belum ada<br/>di knowledge base' + saran"]
        CTX --> LLM{Provider<br/>terkonfigurasi?}
        LLM -->|ya| ST[providers.complete<br/>streaming SSE, retry 2×]
        LLM -->|tidak / gagal| EXT[Mode ekstraktif<br/>2 potongan + skor]
        ST --> OUT[Jawaban + Sumber: S1..]
        EXT --> OUT
    end
    subgraph LOG["6 · Log & Sharing"]
        OUT --> MSG[messages + citations]
        NF --> MSG
        MSG --> QL[query_log + knowledge_log.jsonl]
        FB[Feedback 👍/👎] --> QL
        QL --> AN[Dashboard · analisis tak terjawab<br/>ekspor CSV/JSON]
    end
```

## Lapisan

| Lapisan | Modul | Tanggung jawab |
|---|---|---|
| Presentasi | `app.py`, `theme.py`, `views/*` | Routing 7 halaman, design system (token gelap/terang), state UI, dialog konfirmasi, toast |
| Domain | `core/answer.py`, `core/retrieve.py`, `core/index.py`, `core/chunker.py`, `core/ingest.py`, `core/logs.py` | Pipeline RAG, pencarian hybrid, indeks, ekstraksi, analitik log |
| Integrasi | `core/providers.py` | 6 provider OpenAI-compatible, streaming SSE, timeout 45 dtk, retry 2× backoff, pemetaan error ke bahasa Indonesia |
| Data | `core/store.py`, `core/config.py`, `core/auth.py` | Satu-satunya akses data; SQLite + JSONL; tulis atomik; hash SHA-256 admin |

## Model data (SQLite)

```mermaid
erDiagram
    documents ||--o{ doc_versions : "riwayat"
    documents ||--o{ chunks : "dipotong"
    sessions ||--o{ messages : "berisi"
    messages ||--o| feedback : "dinilai"
    messages ||--o| query_log : "dicatat"
    documents {
        text id PK
        text title
        text content
        text category
        json tags
        text owner
        text source
        text sha256
        int version
        text created_at
        text updated_at
        text deleted_at
    }
    chunks { text id PK
        text doc_id FK
        int idx
        text text
        int tokens
        int start
        int end
        int doc_version }
    sessions { text id PK
        text title
        text created_at
        int pinned }
    messages { text id PK
        text session_id FK
        text role
        text content
        json citations
        real confidence
        int latency_ms
        text provider
        text created_at }
    feedback { text message_id PK
        int rating
        text note
        text created_at }
    query_log { text id PK
        text ts
        text question
        text rewritten
        real confidence
        int answered
        text mode
        text top_doc }
```

`config` disimpan sebagai `data/config.json` (provider, model, temperature, top_k, threshold, theme, admin_hash,
api_keys, custom_base_url) dan ditulis atomik (tmp → `os.replace`).

## Keputusan desain kunci

- **Skor keyakinan absolut, bukan relatif.** BM25 dinormalisasi `s/(s+6)` (bukan dibagi skor maksimum) sehingga
  pertanyaan di luar domain tidak otomatis mendapat skor 1,0. Skor dikalikan √(cakupan kata kueri berbobot IDF):
  kata yang tidak pernah ada di KB (mis. "bitcoin") menurunkan keyakinan.
- **Indeks inkremental.** Tabel `chunks` menyimpan `doc_version`; `refresh()` hanya memotong ulang dokumen yang
  versinya berubah. Sidik jari `id:version` semua dokumen aktif dipakai untuk deteksi stale.
- **Fallback berlapis.** Tanpa key → ekstraktif; key salah/kuota habis/jaringan → pesan Indonesia + ekstraktif;
  di bawah ambang → "belum ada di knowledge base" + tombol tambah dokumen.
