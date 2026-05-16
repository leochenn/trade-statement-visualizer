@echo off
setlocal

cd /d "%~dp0backend"
set "UV_CACHE_DIR=%~dp0backend\.uv-cache"
set "BACKEND_PORT=8000"

where uv >nul 2>nul
if errorlevel 1 (
  echo uv is not available in PATH.
  echo Please install uv or run the backend command manually.
  pause
  exit /b 1
)

for /f "tokens=5" %%P in ('netstat -ano ^| findstr /R /C:":%BACKEND_PORT% .*LISTENING"') do (
  echo Port %BACKEND_PORT% is already in use by process %%P.
  echo Please stop the existing backend process first, or run uvicorn manually with another port.
  echo You can run stop-backend.bat to inspect and optionally stop the process using this port.
  pause
  exit /b 1
)

echo Starting backend at http://127.0.0.1:%BACKEND_PORT% ...
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port %BACKEND_PORT%

echo Backend server stopped.
pause
