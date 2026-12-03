# KB Assistant — frontend Next.js

Antarmuka web (Next.js 16, tema putih + biru pastel) untuk KB Assistant. Logika RAG tetap di Python
(`kb-assistant/core/`), diakses lewat API FastAPI (`kb-assistant/api.py`).

## Menjalankan

Dua terminal:

```bash
# 1) API Python — http://127.0.0.1:8000
cd kb-assistant
pip install -r requirements.txt
python -m uvicorn api:app --port 8000

# 2) Frontend — http://localhost:3000
npm install
npm run dev
```

Request ke `/api/kb/*` diteruskan ke API Python (lihat `next.config.ts`; ganti alamat lewat env `KB_API_URL`).
API key LLM diisi di `kb-assistant/.env`. Password admin demo: `admin123`.

## Struktur

- `src/app/` — halaman: Dashboard, Chat, Capture, Library, Knowledge Log, Settings, Health
- `src/components/` — Sidebar, komponen UI, renderer markdown + chip sitasi
- `src/lib/api.ts` — klien API & tipe data
