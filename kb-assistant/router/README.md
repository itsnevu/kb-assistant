# Model router OpenRouter

Mengirim request chat ke model gratis OpenRouter. Kalau satu model gagal, router otomatis pindah ke
model berikutnya. Kodenya hanya memakai `requests`, tanpa framework agent. Butuh Python 3.11+.

| File | Isi |
|---|---|
| `router.py` | Kelas `Router`: memilih model, fallback, cooldown, routing tool call, log JSON |
| `models.json` | Urutan model (`chain`), model khusus tool (`tool_only_chain`), lama cooldown. Urutan model diatur di sini, tidak di kode |
| `state.json` | Model aktif dan cooldown tiap model, tersimpan antar proses (tidak masuk git) |
| `__main__.py` | CLI |

## Setup

Isi `OPENROUTER_API_KEY` di `kb-assistant/.env` (file ini dibaca otomatis) atau set sebagai environment variable.
Lokasi config dan state bisa diganti lewat `ROUTER_MODELS` dan `ROUTER_STATE`.

## Cara pakai

```python
from router import Router, RouterError

r = Router()
data = r.chat({"messages": [{"role": "user", "content": "Halo"}], "temperature": 0.2})
print(data["choices"][0]["message"]["content"], data["_router"])   # {"model": ..., "attempts": ...}

# Dengan tools: kalau tidak ada model chat yang mendukung tool, request dialihkan ke tool_only_chain.
# Tool call yang dihasilkan dieksekusi lewat handler, lalu model chat merangkum hasilnya.
r.chat({"messages": [...], "tools": [...]}, tool_handlers={"cari": lambda q: ...})
```

## CLI

Jalankan dari folder `kb-assistant`:

```bash
python -m router status              # status tiap model; * = model aktif
python -m router reset <model|all>   # hapus cooldown
python -m router promote <model>     # pindah ke urutan teratas + jadikan aktif
python -m router demote <model>      # pindah ke bawah (tetap di atas last_resort)
python -m router -v ask "Halo"       # tes satu prompt (-v = tampilkan log JSON)
```

## Aturan

- **Sticky.** Router tetap memakai model aktif selama tidak error. Kalau model aktif error atau sedang cooldown,
  router memilih model sehat teratas di `chain`.
- **Dianggap gagal:** HTTP 429, 500, 502, 503, 504, timeout, error jaringan, body kosong, content kosong
  (kecuali balasannya berupa tool call), dan HTTP 200 yang berisi `error`. Kode 4xx lain juga memicu pindah
  model, dengan lama cooldown sama seperti 5xx.
- **HTTP 402:** semua model gratis (`:free` dan `openrouter/free`) langsung masuk cooldown 3600 detik.
- **HTTP 401 atau 403:** langsung error. Ini masalah API key, jadi router tidak mencoba model lain.
- **Retry:** payload yang sama dikirim ulang persis ke model berikutnya. Maksimal 5 percobaan, termasuk
  langkah ringkasan pada alur tool. Setelah itu router melempar `RouterError` yang mencantumkan
  semua kegagalan (`.failures`).
- **Backoff** di antara percobaan: 1, 2, 4, 8 detik, masing-masing ditambah jitter acak hingga 30%.
- **max_ctx:** jumlah token prompt diestimasi sebagai jumlah karakter ÷ 3,5, ditambah `max_tokens`. Model yang
  konteksnya tidak cukup dilewati tanpa dikirimi request.
- **Dukungan tool:** model chat dianggap *tidak* mendukung tool kecuali diberi `"tools": true` di
  `models.json`. Model dengan role `tool_only` selalu dianggap mendukung.
- **state.json:** entri cooldown yang sudah lewat, atau yang lebih tua dari 24 jam, dibuang setiap kali dimuat.
  Penulisan file atomik, tapi tidak ada file lock antar proses.
- **Log** berupa JSON ke logger `router`, dengan field `timestamp`, `model`, `attempt`, `status_code`,
  `latency_ms`, dan `error_type`. Isi prompt tidak pernah ikut dicatat.

## Tes

```bash
pytest -q tests/test_router.py   # semua memakai mock HTTP, tanpa internet
```
