@echo off
setlocal
cd /d "%~dp0"
title VM Manager Launcher

echo Starting VM Manager...
where py >nul 2>&1
if %errorlevel%==0 (
    set "PYTHON=py -3"
) else (
    set "PYTHON=python"
)

start "VM Manager Server" cmd /c "%PYTHON% main.py"
timeout /t 5 /nobreak >nul
start "" "http://localhost:8000"
endlocal
