@echo off
title CeylonGo backend + staff web app (keep this window open)
cd /d "%~dp0backend"

rem Find adb (Android SDK) so the emulator or a USB phone can reach this computer.
set "ADB=adb"
where adb >nul 2>nul || set "ADB=%LOCALAPPDATA%\Android\Sdk\platform-tools\adb.exe"

rem Every 10 seconds, forward the phone's port 8000 to this computer. This keeps
rem working when the emulator is started or restarted after this window opens.
start "" /b cmd /q /c "for /l %%i in () do (""%ADB%"" reverse tcp:8000 tcp:8000 >nul 2>nul & ping -n 11 127.0.0.1 >nul)"

if not exist artifacts\models.joblib (
    echo Training the AI model for the first time, this takes about 2 minutes...
    python -m ml.train || goto :error
)

if not exist "%~dp0web\dist\index.html" (
    where npm >nul 2>nul && (
        echo Building the staff web app for the first time...
        pushd "%~dp0web"
        call npm install
        call npm run build
        popd
    )
)

echo.
echo  CeylonGo backend is starting on http://localhost:8000
echo  Staff web app:     http://localhost:8000/web/
echo     first sign-in: see backend\first-admin-password.txt  (or set ADMIN_PASSWORD in backend\.env)
echo  API documentation: http://localhost:8000/docs
echo  Keep this window open while you use the app. Close it to stop the server.
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
goto :eof

:error
echo.
echo Something went wrong. Install the requirements first:
echo     cd backend
echo     pip install -r requirements.txt
pause
