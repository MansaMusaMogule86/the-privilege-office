@echo off
cd /d "%~dp0"
where py >nul 2>nul
if %ERRORLEVEL% EQU 0 (set PY_CMD=py) else (set PY_CMD=python)
if not exist .venv\Scripts\python.exe (
  %PY_CMD% -m venv .venv
)
call .venv\Scripts\activate.bat
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed. Check your internet connection and Python version.
  pause
  exit /b 1
)
echo.
echo Opening The Privilege Office at http://localhost:8000
python -m app.main
pause
