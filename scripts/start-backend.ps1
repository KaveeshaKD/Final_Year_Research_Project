# Starts the FastAPI backend on http://127.0.0.1:8000 (it also serves the built dashboard and the /docs page).
$Backend = Join-Path (Split-Path -Parent $PSScriptRoot) 'backend'
Push-Location $Backend
try { & .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000 } finally { Pop-Location }
