@echo off
cd /d "%~dp0"
python login.py
if errorlevel 1 goto done
python sync.py --sync
:done
pause
