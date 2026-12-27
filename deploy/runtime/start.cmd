@echo off
setlocal
cd /d "%~dp0"
chcp 65001 >nul
if exist "SmartResume.exe" (
    SmartResume.exe up --open
) else (
    python -X utf8 smartresume.py up --open
)
if errorlevel 1 (
    echo Failed. Check Docker Desktop and extract the complete ZIP first.
    pause
    exit /b 1
)
pause
