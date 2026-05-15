@echo off
setlocal

cd /d "%~dp0backend"
set "UV_CACHE_DIR=%~dp0backend\.uv-cache"

where uv >nul 2>nul
if errorlevel 1 (
  echo uv is not available in PATH.
  echo Please install uv or run the backend command manually.
  pause
  exit /b 1
)

echo Starting backend at http://127.0.0.1:8000 ...
uv run uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

echo Backend server stopped.
pause
