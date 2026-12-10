# One-time setup: Python 3.12 environment, Chronos-3 weights, frontend build and (if missing) a portable MongoDB.
# Usage (from the project folder):  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Backend = Join-Path $Root 'backend'
$Frontend = Join-Path $Root 'frontend'
$Local = Join-Path $env:LOCALAPPDATA 'CeylonGo'

Write-Host '== Python environment (uv, Python 3.12) ==' -ForegroundColor Cyan
python -m pip install --user --quiet uv
Push-Location $Backend
if (-not (Test-Path '.venv')) { python -m uv venv .venv --python 3.12 }
python -m uv pip install --python .venv\Scripts\python.exe -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu --index-strategy unsafe-best-match
Pop-Location

Write-Host '== Chronos-3 foundation model (downloads ~310 MB once) ==' -ForegroundColor Cyan
& (Join-Path $Backend '.venv\Scripts\python.exe') -c "from chronos import BaseChronosPipeline as P; P.from_pretrained('amazon/chronos-3-small', device_map='cpu'); print('Chronos-3 ready')"

Write-Host '== Frontend ==' -ForegroundColor Cyan
Push-Location $Frontend
npm install
npm run build
Pop-Location

Write-Host '== MongoDB ==' -ForegroundColor Cyan
$mongod = Get-Command mongod -ErrorAction SilentlyContinue
$portable = Get-ChildItem -Path $Local -Filter mongod.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
if ($mongod -or $portable) {
  Write-Host 'MongoDB found.'
} else {
  $ver = '8.0.38'
  $zip = Join-Path $env:TEMP "mongodb-$ver.zip"
  New-Item -ItemType Directory -Force $Local | Out-Null
  Write-Host "Downloading MongoDB $ver (portable, no Windows service is installed)..."
  Invoke-WebRequest "https://fastdl.mongodb.org/windows/mongodb-windows-x86_64-$ver.zip" -OutFile $zip
  Expand-Archive $zip -DestinationPath $Local -Force
  Remove-Item $zip
}
Write-Host 'Setup complete. Start everything with:  scripts\start-all.ps1' -ForegroundColor Green
