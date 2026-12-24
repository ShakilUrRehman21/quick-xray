@echo off
setlocal
cd /d "%~dp0"

if not exist "backend\.venv\Scripts\python.exe" (
    echo Backend virtual environment is missing. Follow the backend setup in README.md first.
    pause
    exit /b 1
)
if not exist "frontend\node_modules\next\dist\bin\next" (
    echo Frontend dependencies are missing. Run npm ci in the frontend folder first.
    pause
    exit /b 1
)
where node.exe >nul 2>&1
if errorlevel 1 (
    echo Node.js is not available on PATH. Install Node.js before starting.
    pause
    exit /b 1
)

start "Quick-XRay Backend" /D "%~dp0backend" cmd.exe /k ".venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000"
start "Quick-XRay Frontend" /D "%~dp0frontend" cmd.exe /k "npm run dev"
echo Wait for both terminal windows to report that the servers are ready.
echo Open http://127.0.0.1:3000 in your browser.
echo To stop Quick-XRay, press Ctrl+C in each server window.
pause
