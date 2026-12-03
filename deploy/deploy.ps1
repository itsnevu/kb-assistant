# Deploy KB Assistant ke VPS. Jalankan dari folder Bella:
#   powershell -ExecutionPolicy Bypass -File deploy\deploy.ps1
# Opsional: -Key C:\Users\user\.ssh\nama_kunci   -Domain kb.domainmu.com
param(
  [string]$Server = "root@37.60.232.191",
  [string]$Key = "",
  [string]$Domain = ""
)
$ErrorActionPreference = "Stop"
Set-Location (Split-Path $PSScriptRoot -Parent)
$sshArgs = @()
if ($Key) { $sshArgs = @("-i", $Key) }

Write-Host "1/4 Mengemas kode..."
$tar = Join-Path $env:TEMP "kb-deploy.tar.gz"
tar -czf $tar --exclude=node_modules --exclude=.next --exclude=.git --exclude=__pycache__ `
  --exclude=kb-assistant/data --exclude=kb-assistant/.git --exclude=kb-assistant/router/state.json `
  Dockerfile .dockerignore docker-compose.yml .env.example package.json package-lock.json `
  next.config.ts tsconfig.json next-env.d.ts eslint.config.mjs public src deploy kb-assistant
if ($LASTEXITCODE) { throw "gagal mengemas" }

Write-Host "2/4 Mengirim ke $Server ..."
scp @sshArgs $tar "${Server}:/root/kb-deploy.tar.gz"
if ($LASTEXITCODE) { throw "scp gagal" }

Write-Host "3/4 Menyiapkan server (Docker, firewall, .env)..."
$remote = @"
set -e
command -v docker >/dev/null || curl -fsSL https://get.docker.com | sh
mkdir -p /root/kb && tar -xzf /root/kb-deploy.tar.gz -C /root/kb && rm /root/kb-deploy.tar.gz
cd /root/kb
if [ -n '$Domain' ]; then echo 'DOMAIN=$Domain' > .env; else echo 'DOMAIN=:80' > .env; fi
if command -v ufw >/dev/null; then ufw allow 22 >/dev/null; ufw allow 80 >/dev/null; ufw allow 443 >/dev/null; fi
echo '4/4 Build & jalankan (beberapa menit)...'
docker compose up -d --build
docker compose ps
"@
ssh @sshArgs $Server ($remote -replace "`r", "")
if ($LASTEXITCODE) { throw "deploy gagal" }

if ($Domain) { Write-Host "`nSelesai: https://$Domain" } else { Write-Host "`nSelesai: http://$($Server.Split('@')[1])" }
