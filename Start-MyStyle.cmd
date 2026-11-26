@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run Setup-AutoZombie.ps1 first.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -X utf8 -u -m autozombie --agent --mode goldies --serial emulator-5554 --minutes 120 --max-attacks unlimited --max-refills unlimited
pause
