@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist "SmartResume.exe" (
    SmartResume.exe stop
) else (
    python -X utf8 smartresume.py stop
)
if errorlevel 1 (
    pause
    exit /b 1
)
pause
