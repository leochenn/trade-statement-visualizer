@echo off
setlocal

cd /d "%~dp0frontend"
set "npm_config_cache=%~dp0.npm-cache"

where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo npm.cmd is not available in PATH.
  echo Please install Node.js or run the frontend command manually.
  pause
  exit /b 1
)

if not exist "node_modules" (
  echo frontend\node_modules was not found.
  echo Please run npm.cmd install in the frontend directory first.
  pause
  exit /b 1
)

echo Starting frontend at http://127.0.0.1:5173 ...
call npm.cmd run dev -- --host 127.0.0.1 --port 5173

echo Frontend server stopped.
pause
