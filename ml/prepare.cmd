@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if not exist ".venv\Scripts\python.exe" (
    python -m venv .venv || goto failed
)
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto failed
".venv\Scripts\python.exe" prepare.py || goto failed
echo Dataset summary saved in ml\data\counts.json
pause
exit /b 0
:failed
echo Preparation failed. Check the error above before retrying.
pause
exit /b 1
