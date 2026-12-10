# Starts MongoDB on 127.0.0.1:27017 (an installed mongod, or the portable copy from setup.ps1).
$ErrorActionPreference = 'Stop'
$Local = Join-Path $env:LOCALAPPDATA 'CeylonGo'
$client = New-Object Net.Sockets.TcpClient
try { $client.Connect('127.0.0.1', 27017); $up = $true } catch { $up = $false } finally { $client.Dispose() }
if ($up) { Write-Host 'MongoDB is already running on 27017.'; return }
$exe = (Get-Command mongod -ErrorAction SilentlyContinue).Source
if (-not $exe) { $exe = (Get-ChildItem -Path $Local -Filter mongod.exe -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1).FullName }
if (-not $exe) { throw 'mongod not found. Run scripts\setup.ps1 or install MongoDB Community Server.' }
$data = Join-Path $Local 'mongo-data'
$logs = Join-Path $Local 'logs'
New-Item -ItemType Directory -Force $data, $logs | Out-Null
Start-Process -FilePath $exe -ArgumentList @('--dbpath', "`"$data`"", '--bind_ip', '127.0.0.1', '--port', '27017', '--logpath', "`"$logs\mongod.log`"", '--logappend') -WindowStyle Hidden
Start-Sleep -Seconds 2
Write-Host "MongoDB started ($exe), data in $data"
