# Starts the Vite dev server with hot reload on http://localhost:5173 (proxies /api to the backend on 8000).
$Frontend = Join-Path (Split-Path -Parent $PSScriptRoot) 'frontend'
Push-Location $Frontend
try { npm run dev } finally { Pop-Location }
