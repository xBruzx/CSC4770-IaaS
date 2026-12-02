@echo off
setlocal
cd /d "%~dp0"
title VM Manager - Development Mode

set "HYPERVISOR=fake"

echo Starting VM Manager in development mode...

where py >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)

start "VM Manager Server" cmd /c "%PYTHON% -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload"

timeout /t 5 /nobreak >nul

start "" "http://localhost:8000"

endlocal