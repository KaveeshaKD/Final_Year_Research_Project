# Starts MongoDB and the backend in a new window, then opens the dashboard at http://127.0.0.1:8000
$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'start-mongo.ps1')
Start-Process powershell -ArgumentList @('-NoExit', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $PSScriptRoot 'start-backend.ps1')`"")
Write-Host 'Waiting for the API...'
for ($i = 0; $i -lt 90; $i++) {
  try { Invoke-RestMethod http://127.0.0.1:8000/api/health -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep -Seconds 1 }
}
Start-Process 'http://127.0.0.1:8000'
Write-Host 'Dashboard: http://127.0.0.1:8000    API docs: http://127.0.0.1:8000/docs' -ForegroundColor Green
Write-Host 'On first start the models are trained automatically (a few minutes); the top bar shows progress.'
