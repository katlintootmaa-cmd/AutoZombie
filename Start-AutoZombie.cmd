@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Run setup first: powershell -ExecutionPolicy Bypass -File Setup-AutoZombie.ps1
    pause
    exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m autozombie %*
