@echo off
cd /d "%~dp0"
set "SMARTRESUME_BOSS_EXE=%~dp0boss.exe"
boss.exe login
if errorlevel 1 goto failed
python\python.exe -I -B -X utf8 -c "import subprocess,json,sys; data=json.loads(subprocess.check_output([sys.executable,'-I','-B','-X','utf8','boss_search.py','Python'])); print('Verified jobs:',len(data.get('jobs',[]))); sys.exit(0 if data.get('jobs') else 1)"
if errorlevel 1 goto failed
start "" "%~dp0SmartResume.exe"
exit /b 0
:failed
echo No verified jobs. Please check the login or use the official website.
pause
exit /b 1
