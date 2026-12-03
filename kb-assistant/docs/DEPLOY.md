# Panduan Deploy

Aplikasi berjalan penuh tanpa API key. Secrets di bawah bersifat **opsional** kecuali `KB_ADMIN_PASSWORD`
(sangat disarankan diganti untuk deploy publik).

## Variabel / secrets

| Nama | Wajib? | Keterangan |
|---|---|---|
| `KB_ADMIN_PASSWORD` | disarankan | Password admin awal (default `admin123`). Di-hash SHA-256 saat config pertama dibuat. |
| `KB_AUTOSEED` | opsional | `1` = muat 12 dokumen contoh otomatis saat disk kosong (berguna di hosting gratis yang disknya sementara). |
| `GROQ_API_KEY` | opsional | https://console.groq.com/keys |
| `GEMINI_API_KEY` | opsional | https://aistudio.google.com/apikey |
| `OPENROUTER_API_KEY` | opsional | https://openrouter.ai/keys (pakai model berakhiran `:free`) |
| `CEREBRAS_API_KEY` | opsional | https://cloud.cerebras.ai |
| `CUSTOM_BASE_URL`, `CUSTOM_API_KEY` | opsional | Endpoint OpenAI-compatible lain |
| `KB_DATA_DIR` | opsional | Lokasi folder data (default `./data`) |

Key dari environment selalu diutamakan di atas key yang disimpan lewat halaman Settings. Provider dan model
default (`groq` / `llama-3.1-8b-instant`) dapat diubah admin di Settings.

## A. Streamlit Community Cloud

1. Push folder `kb-assistant/` ke repositori GitHub (publik atau privat). `data/` dan `.env` sudah di-`.gitignore`.
2. Buka https://share.streamlit.io → **Create app** → pilih repo, branch, dan **Main file path** `app.py`
   (atau `kb-assistant/app.py` bila repo berisi folder induk).
3. **Advanced settings → Python version** 3.11 atau 3.12.
4. **Secrets** (format TOML; kunci tingkat atas otomatis menjadi environment variable):

   ```toml
   KB_ADMIN_PASSWORD = "ganti-dengan-password-kuat"
   KB_AUTOSEED = "1"
   GROQ_API_KEY = "gsk_..."
   # GEMINI_API_KEY = "..."
   # OPENROUTER_API_KEY = "..."
   ```

5. **Deploy**. Setelah aktif, cek `https://<app>.streamlit.app/_stcore/health` → `ok`, lalu buka halaman
   **Health** di aplikasi.

Catatan: disk Streamlit Cloud bersifat sementara. Dokumen yang ditambahkan akan hilang saat aplikasi tidur atau
di-reboot. Untuk demo, `KB_AUTOSEED=1` memastikan data contoh selalu ada; untuk data nyata, ekspor
**Library → Admin & Backup → Unduh backup JSON** secara berkala dan impor kembali bila perlu.

## B. Hugging Face Spaces (Docker)

1. Buat Space baru → **SDK: Docker** → template *Blank*.
2. Salin isi folder `kb-assistant/` ke root repo Space (termasuk `Dockerfile`).
3. Tambahkan blok metadata berikut **di paling atas** `README.md` milik Space:

   ```yaml
   ---
   title: KB Assistant
   emoji: 📚
   colorFrom: indigo
   colorTo: gray
   sdk: docker
   app_port: 8501
   pinned: false
   ---
   ```

4. **Settings → Variables and secrets**: tambahkan `KB_ADMIN_PASSWORD` dan (opsional) `GROQ_API_KEY` dsb. sebagai
   *Secrets*. `KB_AUTOSEED=1` sudah diset di Dockerfile.
5. Push. Space akan build image `python:3.11-slim`, menjalankan `streamlit run app.py --server.port=8501`, dan
   HEALTHCHECK Docker memanggil `/_stcore/health`.

Penyimpanan Space gratis juga sementara; aktifkan *Persistent storage* (berbayar) dan set
`KB_DATA_DIR=/data` bila perlu data permanen, atau gunakan backup JSON.

## C. Server sendiri / VPS

```bash
docker build -t kb-assistant .
docker run -d --name kb -p 8501:8501 -v kb-data:/app/data \
  -e KB_ADMIN_PASSWORD='password-kuat' -e GROQ_API_KEY='gsk_...' kb-assistant
curl -sf http://localhost:8501/_stcore/health
```

Volume `kb-data` membuat data persisten. Pasang reverse proxy (Caddy/Nginx) dengan dukungan WebSocket untuk HTTPS.

## Checklist pasca-deploy

- [ ] `/_stcore/health` mengembalikan `ok`
- [ ] Halaman **Health**: semua ✅ (provider ⚠️ wajar bila tanpa key)
- [ ] Chat: "Berapa hari cuti tahunan karyawan tetap?" → jawaban bersitasi
- [ ] Settings → **Test koneksi** berhasil (bila key diisi)
- [ ] Password admin bukan `admin123`
