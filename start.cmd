@echo off
cd /d "%~dp0"
echo Starting ShuaXue...
start "ShuaXue Backend" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-backend.ps1"
start "ShuaXue Frontend" powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-frontend.ps1"
echo Waiting for services (first run may take 10s)...
timeout /t 10 >nul
start "" "http://127.0.0.1:3000"
echo Browser opened. Close the two PowerShell windows to stop.
