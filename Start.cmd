@echo off
cd /d "%~dp0"
if not exist backend\.venv\Scripts\python.exe goto setup
if not exist frontend\node_modules\vite goto setup
docker info >nul 2>&1 || goto dockererror
set FOGSHIELD_ENV=local
set AWS_EC2_METADATA_DISABLED=true
set FOGSHIELD_OSRM_URL=https://router.project-osrm.org
set VITE_AUTH_MODE=local
start "FogShield backend 8000" /D "%CD%\backend" cmd /k ".venv\Scripts\python.exe -m uvicorn local_server:app --host 127.0.0.1 --port 8000"
start "FogShield SAM 3000" cmd /k "sam\Start-API.cmd"
echo Wait for SAM on port 3000 before using http://127.0.0.1:5175/planner
node website-cities.mjs
pause
exit /b
:setup
echo Run Setup.cmd first.
pause
exit /b 1
:dockererror
echo Start Docker Desktop with Linux containers first.
pause
exit /b 1
