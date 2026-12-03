# Deploy KB Assistant ke VPS

Isi stack (docker compose):
- **api**: FastAPI Python (`kb-assistant/`), data tersimpan di volume `kb-data`
- **web**: Next.js (tampilan)
- **caddy**: pintu masuk port 80/443 + HTTPS otomatis

Spesifikasi minimal VPS: 1 vCPU, 1 GB RAM (disarankan 2 GB), Ubuntu 22.04/24.04.

## 1. Siapkan VPS (sekali saja)

```bash
ssh root@IP-VPS
curl -fsSL https://get.docker.com | sh
ufw allow 22 && ufw allow 80 && ufw allow 443 && ufw --force enable
```

## 2. Kirim kode ke VPS

Lewat GitHub:
```bash
git clone https://github.com/USERNAME/REPO.git kb && cd kb
```
Atau dari Windows tanpa GitHub (PowerShell, di folder Bella):
```powershell
scp -r Dockerfile .dockerignore docker-compose.yml package.json package-lock.json next.config.ts tsconfig.json next-env.d.ts eslint.config.mjs public src deploy kb-assistant root@IP-VPS:/root/kb/
```

## 3. Isi rahasia

```bash
cd /root/kb
nano kb-assistant/.env      # API key + KB_ADMIN_PASSWORD (format sama dengan .env lokal)
cp .env.example .env
nano .env                   # DOMAIN=kb.domainmu.com  (atau hapus untuk pakai IP)
```

Pakai domain? Buat A-record `kb.domainmu.com` -> IP VPS dulu, baru lanjut.

## 4. Jalankan

```bash
docker compose up -d --build
docker compose ps           # semua harus "running" / "healthy"
```

Buka `https://kb.domainmu.com` (atau `http://IP-VPS`).
Saat pertama jalan, 12 dokumen contoh dimuat otomatis.
Masuk admin di **Pengaturan**, pilih provider/model (mis. OpenRouter `openrouter/free`), simpan.

## Perawatan

| Perlu | Perintah |
|---|---|
| Lihat log | `docker compose logs -f api` |
| Update kode | `git pull && docker compose up -d --build` |
| Restart | `docker compose restart` |
| Backup data | `docker compose cp api:/data ./backup-data` |
| Stop | `docker compose down` (data tetap aman di volume) |
