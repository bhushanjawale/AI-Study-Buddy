@echo off
cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    set "PYTHON_CMD=.venv\Scripts\python.exe"
) else if exist "venv\Scripts\python.exe" (
    set "PYTHON_CMD=venv\Scripts\python.exe"
) else (
    set "PYTHON_CMD=python"
)

echo Starting AI Study Buddy...
start "AI Study Buddy Backend" cmd /k "%PYTHON_CMD% run.py"

ping 127.0.0.1 -n 4 >nul
start "" "http://localhost:5000"

echo The app is starting in your browser.
echo If it does not open, visit: http://localhost:5000
exit /b 0
