# Jalankan API Python (jendela baru) + frontend Next.js (jendela ini).
# Pakai:  powershell -ExecutionPolicy Bypass -File .\start.ps1
$root = $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\kb-assistant'; python -m uvicorn api:app --port 8000"
Set-Location $root
npm run dev
